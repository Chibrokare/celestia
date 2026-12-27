// CELESTIA RTC module, emulated: the firmware image itself (celestia-fw.uf2) runs on an
// emulated RP2040 (rp2040js), wired to a DS3231 and an AT24C32 modelled from their data
// sheets. See README.md for what this covers and what only real hardware can show.
//
// Everything runs on the simulated clock of the emulator: no wall clock is read. The
// emulation is driven on standard input, one directive per line (see the end of the file);
// each directive is answered by the lines the module sent ("> micros text"), an optional
// state ("= json") and "# micros", the simulated time reached.
import { readFileSync } from 'node:fs';
import { createInterface } from 'node:readline';
import { I2CMode, RP2040, USBCDC } from 'rp2040js';

const options = Object.fromEntries(
  process.argv.slice(2).map((argument) => argument.replace(/^--/, '').split('=')),
);
const number = (name, fallback) => (name in options ? Number(options[name]) : fallback);

// Wiring of firmware/src/main.c.
const PIN_SQW = 6;
const PIN_JUMPER = 7;
const FLASH_START = 0x10000000;
const CYCLE_NANOS = 8; // 125 MHz

const mcu = new RP2040();
const clock = mcu.clock;
mcu.logger = { debug() {}, info() {}, warn() {}, error() {} };
let fatal = null;
mcu.onBreak = (code) => {
  // The SDK ends in a breakpoint on a panic or an unhandled fault; so does rom.S.
  fatal = fatal ?? `point d'arrêt ${code} à 0x${mcu.core.PC.toString(16)}`;
};

function loadRom(path) {
  const bytes = readFileSync(path);
  const padded = new Uint8Array(Math.ceil(bytes.length / 4) * 4);
  padded.set(bytes);
  mcu.loadBootrom(new Uint32Array(padded.buffer));
}

function loadUF2(path) {
  const image = readFileSync(path);
  if (image.length === 0 || image.length % 512 !== 0) {
    throw new Error(`image UF2 de taille inattendue : ${image.length}`);
  }
  for (let at = 0; at < image.length; at += 512) {
    if (image.readUInt32LE(at) !== 0x0a324655 || image.readUInt32LE(at + 4) !== 0x9e5d5157 ||
        image.readUInt32LE(at + 508) !== 0x0ab16f30) {
      throw new Error(`bloc UF2 invalide à l'octet ${at}`);
    }
    const address = image.readUInt32LE(at + 12);
    const size = image.readUInt32LE(at + 16);
    mcu.flash.set(image.subarray(at + 32, at + 32 + size), address - FLASH_START);
  }
  return image.length / 512;
}

// ---------------------------------------------------------------- DS3231 ----
// Data sheet "DS3231 Extremely Accurate I2C-Integrated RTC/TCXO/Crystal": registers 00h-12h,
// 1 Hz square wave on INT/SQW when INTCN = 0 and RS2 = RS1 = 0, countdown chain reset by
// a write of the seconds register, OSF cleared only by writing 0.
const bcd = (value) => (Math.floor(value / 10) << 4) | (value % 10);
const fromBcd = (value) => (value >> 4) * 10 + (value & 15);
const MONTH_DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
const monthDays = (month, year) => MONTH_DAYS[month - 1] + (month === 2 && year % 4 === 0 ? 1 : 0);

class DS3231 {
  constructor() {
    this.present = number('ds3231', 1) === 1;
    // Seconds, minutes, hours (24 h), day of week, date, month, year: BCD, as in the chip.
    this.time = [0, 0, 0, 7, 1, 1, 0];
    this.ram = new Uint8Array(0x13);
    this.ram[0x0e] = 0x1c; // power-on value: INTCN = 1, no square wave
    this.ram[0x0f] = number('osf', 1) ? 0x88 : 0x08; // a new chip has its OSF flag raised
    this.setTemperature(number('temp', 25.25));
    this.ppm = number('ppm', 0); // frequency error of this crystal; positive runs fast
    this.agingPpm = number('aging-ppm', 0.1); // per step of the aging register (typical, 25 °C)
    // 1: the square wave is forced low when the chain is reset (the data sheet has it go
    // high 500 ms after the write); 0: it keeps its level until the next second.
    this.resetEdge = number('reset-edge', 1) === 1;
    this.pointer = 0;
    this.first = true;
    this.latched = this.time.slice();
    this.level = true;
    this.pin = true;
    this.edges = 0;
    this.nextSecondNanos = 0;
    this.half = clock.createAlarm(() => {
      this.level = true;
      this.drive();
    });
    this.full = clock.createAlarm(() => {
      this.tick();
      this.level = false;
      this.drive();
      this.restart(this.periodNanos);
    });
    if ('rtc' in options) this.setSeconds(Number(options.rtc));
    this.restart(number('phase-us', 400000) * 1000);
  }

  setTemperature(celsius) {
    const quarters = Math.round(celsius * 4);
    this.ram[0x11] = (quarters >> 2) & 0xff;
    this.ram[0x12] = (quarters & 3) << 6;
  }

  /** Set the calendar from seconds since 2000-01-01 (test set-up, not an I2C write). */
  setSeconds(seconds) {
    let days = Math.floor(seconds / 86400);
    const inDay = seconds % 86400;
    const weekday = ((days + 6) % 7) + 1; // 2000-01-01 was a Saturday: day 7
    let year = 0;
    while (days >= (year % 4 === 0 ? 366 : 365)) days -= year++ % 4 === 0 ? 366 : 365;
    let month = 1;
    while (days >= monthDays(month, year)) days -= monthDays(month++, year);
    this.time = [bcd(inDay % 60), bcd(Math.floor(inDay / 60) % 60), bcd(Math.floor(inDay / 3600)),
                 weekday, bcd(days + 1), bcd(month), bcd(year)];
  }

  get periodNanos() {
    const aging = (this.ram[0x10] << 24) >> 24;
    // A positive aging value adds capacitance: the oscillator slows down.
    return 1e9 / (1 + (this.ppm - aging * this.agingPpm) * 1e-6);
  }

  drive() {
    // Open drain output with the pull-up of the microcontroller; INTCN = 1: no square wave.
    const squareWave = (this.ram[0x0e] & 0x1c) === 0;
    const pin = this.present && squareWave ? this.level : true;
    if (pin !== this.pin) {
      this.pin = pin;
      if (!pin) this.edges++;
      mcu.gpio[PIN_SQW].setInputValue(pin);
    }
  }

  /** The next second begins remainingNanos from now. */
  restart(remainingNanos) {
    const period = this.periodNanos;
    this.half.cancel();
    this.full.cancel();
    this.nextSecondNanos = clock.nanos + remainingNanos;
    if (remainingNanos > period / 2) this.half.schedule(remainingNanos - period / 2);
    this.full.schedule(remainingNanos);
  }

  /** One more second, with the calendar of the chip (leap years every four years). */
  tick() {
    const t = this.time.map(fromBcd);
    if (++t[0] > 59) {
      t[0] = 0;
      if (++t[1] > 59) {
        t[1] = 0;
        if (++t[2] > 23) {
          t[2] = 0;
          t[3] = (t[3] % 7) + 1;
          if (++t[4] > monthDays(t[5], t[6])) {
            t[4] = 1;
            if (++t[5] > 12) {
              t[5] = 1;
              t[6] = (t[6] + 1) % 100;
            }
          }
        }
      }
    }
    this.time = [bcd(t[0]), bcd(t[1]), bcd(t[2]), t[3], bcd(t[4]), bcd(t[5]), bcd(t[6])];
  }

  /** Run on the battery for a while with the microcontroller off. */
  advance(nanos) {
    let remaining = this.nextSecondNanos - clock.nanos;
    const period = this.periodNanos;
    if (nanos < remaining) {
      remaining -= nanos;
    } else {
      const whole = Math.floor((nanos - remaining) / period);
      for (let i = 0; i <= whole; i++) this.tick();
      remaining = period - (nanos - remaining - whole * period);
    }
    this.restart(remaining);
  }

  connect() {
    this.first = true;
    this.latched = this.time.slice(); // the time registers are copied at each START
    return this.present;
  }

  write(value) {
    if (this.first) {
      this.pointer = value % 0x13;
      this.first = false;
      return true;
    }
    const register = this.pointer;
    if (register < 7) {
      this.time[register] = value & [0x7f, 0x7f, 0x3f, 0x07, 0x3f, 0x9f, 0xff][register];
      if (register === 0) {
        if (this.resetEdge) this.level = false;
        this.drive();
        this.restart(this.periodNanos);
      }
    } else if (register === 0x0f) {
      // OSF, A2F and A1F can only be cleared; EN32kHz is writable; BSY is read-only.
      this.ram[register] = (this.ram[register] & value & 0x83) | (value & 0x08);
    } else if (register < 0x11) {
      this.ram[register] = value;
      this.drive();
    } // 11h and 12h (temperature) are read-only
    this.pointer = (register + 1) % 0x13;
    return true;
  }

  read() {
    const register = this.pointer;
    if (register === 0 && !this.first) this.latched = this.time.slice();
    this.first = false;
    this.pointer = (register + 1) % 0x13;
    return register < 7 ? this.latched[register] : this.ram[register];
  }

  stop() {}
}

// --------------------------------------------------------------- AT24C32 ----
// Data sheet "AT24C32/64": 4096 bytes, two address bytes, pages of 32 bytes that wrap
// within the page, no acknowledge during the write cycle (10 ms at most).
class AT24C32 {
  constructor() {
    this.present = number('eeprom', 1) === 1;
    this.memory = new Uint8Array(4096).fill(0xff);
    this.pointer = 0;
    this.count = 0;
    this.buffer = [];
    this.writing = false;
    this.busyUntilNanos = 0;
    this.cycleNanos = number('eeprom-cycle-us', 10000) * 1000;
    this.writes = 0;
    this.refused = 0;
  }

  connect(mode) {
    if (!this.present) return false;
    if (clock.nanos < this.busyUntilNanos) {
      this.refused++;
      return false;
    }
    this.count = 0;
    this.buffer = [];
    this.writing = mode === I2CMode.Write;
    return true;
  }

  write(value) {
    if (this.count === 0) this.pointer = (value & 0x0f) << 8;
    else if (this.count === 1) this.pointer |= value;
    else this.buffer.push(value);
    this.count++;
    return true;
  }

  read() {
    const value = this.memory[this.pointer];
    this.pointer = (this.pointer + 1) % 4096;
    return value;
  }

  stop() {
    if (this.writing && this.buffer.length > 0) {
      const page = this.pointer & ~31;
      let offset = this.pointer & 31;
      for (const value of this.buffer) {
        this.memory[page + offset] = value;
        offset = (offset + 1) % 32;
      }
      this.pointer = page + offset;
      this.busyUntilNanos = clock.nanos + this.cycleNanos;
      this.writes++;
    }
    this.buffer = [];
    this.writing = false;
  }
}

// --------------------------------------------------------------- I2C bus ----
const rtc = new DS3231();
const eeprom = new AT24C32();
const devices = { 0x68: rtc, [number('eeprom-address', 0x57)]: eeprom };
const i2c = mcu.i2c[0];
const bus = { device: null, transactions: 0, trace: [] };
const TX_EMPTY = 1 << 4;
const trace = (kind, value) => {
  bus.trace.push([Math.round(clock.nanos / 1000), kind, value]);
  if (bus.trace.length > 400) bus.trace.shift();
};
// Each bit lasts the SCL period the firmware programmed (counts of the 125 MHz clock).
const bitNanos = () => (i2c.fsClockHighPeriod + i2c.fsClockLowPeriod || 312) * CYCLE_NANOS;
const later = (bits, callback) => clock.createAlarm(callback).schedule(bits * bitNanos());
i2c.onStart = () => {
  trace('S', 0);
  later(1, () => i2c.completeStart());
};
i2c.onConnect = (address, mode) =>
  later(9, () => {
    const device = devices[address];
    const acknowledged = !!device && device.connect(mode);
    bus.device = acknowledged ? device : null;
    bus.transactions++;
    trace(acknowledged ? 'A' : 'N', address);
    i2c.completeConnect(acknowledged);
    // DW_apb_i2c: an abort flushes the transmit FIFO, so TX_EMPTY reads 1. The emulator
    // (rp2040js 1.4.4) only raises it when a byte leaves the FIFO; without this, an
    // address that does not answer costs the firmware its whole I2C timeout.
    if (!acknowledged) i2c.setInterrupts(TX_EMPTY);
  });
i2c.onWriteByte = (value) =>
  later(9, () => {
    trace('W', value);
    i2c.completeWrite(bus.device ? bus.device.write(value) : false);
  });
i2c.onReadByte = () => later(9, () => i2c.completeRead(bus.device ? bus.device.read() : 0xff));
i2c.onStop = () =>
  later(1, () => {
    if (bus.device) bus.device.stop();
    bus.device = null;
    i2c.completeStop();
  });

// ------------------------------------------------------------- USB (CDC) ----
// Latency of the host side, each way, with an optional pseudo-random part (seeded: the
// same run gives the same result). Order is kept, as on a real link.
const latencyNanos = number('usb-latency-us', 300) * 1000;
const jitterNanos = number('usb-jitter-us', 0) * 1000;
let seed = number('seed', 1) >>> 0;
const random = () => {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed / 4294967296;
};
const cdc = new USBCDC(mcu.usbCtrl);
let connected = false;
let received = '';
const delivered = []; // lines that reached the host: [micros, text]
const queues = { toHost: { at: 0, items: [] }, toDevice: { at: 0, items: [] } };
function enqueue(queue, item, deliver) {
  queue.at = Math.max(queue.at, clock.nanos + latencyNanos + random() * jitterNanos);
  queue.items.push(item);
  clock.createAlarm(() => deliver(queue.items.shift())).schedule(queue.at - clock.nanos);
}
cdc.onDeviceConnected = () => {
  connected = true;
};
cdc.onSerialData = (buffer) =>
  enqueue(queues.toHost, Buffer.from(buffer).toString('latin1'), (text) => {
    received += text;
    let end;
    while ((end = received.indexOf('\n')) >= 0) {
      delivered.push([Math.floor(clock.nanos / 1000), received.slice(0, end).replace(/\r$/, '')]);
      received = received.slice(end + 1);
    }
  });
// The host hands its bytes over as the device takes them: at most one packet (64 bytes)
// waits in the emulated host controller, whose own buffer holds 512 bytes.
const hostBytes = [];
const pump = clock.createAlarm(() => {
  while (hostBytes.length > 0 && cdc.txFIFO.itemCount < 64) cdc.sendSerialByte(hostBytes.shift());
  if (hostBytes.length > 0) pump.schedule(125000);
});
const toDevice = (text) =>
  enqueue(queues.toDevice, text, (bytes) => {
    const idle = hostBytes.length === 0;
    hostBytes.push(...Buffer.from(bytes, 'latin1'));
    if (idle) pump.schedule(0);
  });

// ----------------------------------------------------------------- Start ----
loadRom(options.rom);
const blocks = loadUF2(options.image);
if ('restore' in options) {
  // The chips as they were (battery-backed), then running alone for off-seconds.
  const saved = JSON.parse(readFileSync(options.restore, 'utf8'));
  rtc.time = saved.time;
  rtc.ram.set(Buffer.from(saved.ram, 'hex'));
  eeprom.memory.set(Buffer.from(saved.eeprom, 'hex'));
  rtc.restart(saved.remainingNanos);
  rtc.advance(number('off-seconds', 0) * 1e9);
}
mcu.gpio[PIN_JUMPER].setInputValue(number('jumper', 0) !== 1); // fitted: tied to ground
mcu.gpio[PIN_SQW].setInputValue(true);
mcu.core.PC = FLASH_START;

function run(untilNanos, stopAtLine) {
  const core = mcu.core;
  const before = delivered.length;
  while (clock.nanos < untilNanos && fatal === null && !(stopAtLine && delivered.length > before)) {
    if (core.waiting) {
      clock.tick(Math.min(clock.nanosToNextAlarm, untilNanos - clock.nanos));
    } else {
      clock.tick(core.executeInstruction() * CYCLE_NANOS);
    }
  }
}

function state() {
  return {
    connected,
    time: rtc.time.map((value) => value.toString(16).padStart(2, '0')).join(' '),
    control: rtc.ram[0x0e],
    status: rtc.ram[0x0f],
    aging: (rtc.ram[0x10] << 24) >> 24,
    generation: rtc.ram[0x07] | (rtc.ram[0x08] << 8),
    edges: rtc.edges,
    nextSecondMicros: Math.floor(rtc.nextSecondNanos / 1000),
    i2cTransactions: bus.transactions,
    sclBitNanos: (i2c.fsClockHighPeriod + i2c.fsClockLowPeriod) * CYCLE_NANOS,
    eepromWrites: eeprom.writes,
    eepromRefused: eeprom.refused,
    eepromHead: Buffer.from(eeprom.memory.subarray(0, 16)).toString('hex'),
    pins: Object.fromEntries([4, 5, PIN_SQW, PIN_JUMPER].map((pin) => [pin, {
      function: mcu.gpio[pin].functionSelect,
      pullUp: mcu.gpio[pin].pullupEnabled,
      input: mcu.gpio[pin].inputValue,
    }])),
  };
}

// Directives:
//   RUN <micros>     run until the simulated time reaches <micros>
//   NEXT <micros>    run until a line reaches the host, <micros> at most
//   LINE <text>      the host sends <text> and a line feed
//   RAW <hex>        the host sends these bytes
//   JUMPER 0|1       remove or fit the write-enable jumper
//   DS3231 0|1       unplug or plug the DS3231
//   OSF              the oscillator of the DS3231 stopped (flag raised)
//   STATE, TRACE     state of the chips and pins; last I2C events
//   DUMP             what the battery keeps (for --restore)
console.log(`! ${blocks} blocs`);
const input = createInterface({ input: process.stdin });
input.on('line', (line) => {
  const [command, ...rest] = line.split(' ');
  const argument = rest.join(' ');
  if (command === 'RUN') run(Number(argument) * 1000, false);
  else if (command === 'NEXT') run(clock.nanos + Number(argument) * 1000, true);
  else if (command === 'LINE') toDevice(`${argument}\n`);
  else if (command === 'RAW') toDevice(Buffer.from(argument, 'hex').toString('latin1'));
  else if (command === 'JUMPER') mcu.gpio[PIN_JUMPER].setInputValue(argument !== '1');
  else if (command === 'DS3231') {
    rtc.present = argument === '1';
    rtc.drive();
  } else if (command === 'OSF') rtc.ram[0x0f] |= 0x80;
  else if (command === 'STATE') console.log(`= ${JSON.stringify(state())}`);
  else if (command === 'TRACE') console.log(`= ${JSON.stringify(bus.trace)}`);
  else if (command === 'DUMP') {
    console.log(`= ${JSON.stringify({
      time: rtc.time,
      ram: Buffer.from(rtc.ram).toString('hex'),
      eeprom: Buffer.from(eeprom.memory).toString('hex'),
      remainingNanos: rtc.nextSecondNanos - clock.nanos,
    })}`);
  } else fatal = fatal ?? `directive inconnue : ${command}`;
  for (const [at, text] of delivered.splice(0)) console.log(`> ${at} ${text}`);
  if (fatal !== null) console.log(`! ${fatal}`);
  console.log(`# ${Math.floor(clock.nanos / 1000)}`);
});
input.on('close', () => process.exit(0));
