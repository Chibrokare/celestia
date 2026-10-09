static void t_p06e(int *status)
/*
**  - - - - - - -
**   t _ p 0 6 e
**  - - - - - - -
**
**  Test eraP06e function.
**
**  Returned:
**     status    int         FALSE = success, TRUE = fail
**
**  Called:  eraP06e, vvd
**
**  This revision:  2020 May 30
*/
{
    double eps0, psia, oma, bpa, bqa, pia, bpia,
           epsa, chia, za, zetaa, thetaa, pa, gam, phi, psi;


   eraP06e(2400000.5, 52541.0, &eps0, &psia, &oma, &bpa,
           &bqa, &pia, &bpia, &epsa, &chia, &za,
           &zetaa, &thetaa, &pa, &gam, &phi, &psi);

   vvd(eps0, 0.4090926006005828715, 1e-14,
       "eraP06e", "eps0", status);
   vvd(psia, 0.6664369630191613431e-3, 1e-14,
       "eraP06e", "psia", status);
   vvd(oma , 0.4090925973783255982, 1e-14,
       "eraP06e", "oma", status);
   vvd(bpa, 0.5561149371265209445e-6, 1e-14,
       "eraP06e", "bpa", status);
   vvd(bqa, -0.6191517193290621270e-5, 1e-14,
       "eraP06e", "bqa", status);
   vvd(pia, 0.6216441751884382923e-5, 1e-14,
       "eraP06e", "pia", status);
   vvd(bpia, 3.052014180023779882, 1e-14,
       "eraP06e", "bpia", status);
   vvd(epsa, 0.4090864054922431688, 1e-14,
       "eraP06e", "epsa", status);
   vvd(chia, 0.1387703379530915364e-5, 1e-14,
       "eraP06e", "chia", status);
   vvd(za, 0.2921789846651790546e-3, 1e-14,
       "eraP06e", "za", status);
   vvd(zetaa, 0.3178773290332009310e-3, 1e-14,
       "eraP06e", "zetaa", status);
   vvd(thetaa, 0.2650932701657497181e-3, 1e-14,
       "eraP06e", "thetaa", status);
   vvd(pa, 0.6651637681381016288e-3, 1e-14,
       "eraP06e", "pa", status);
   vvd(gam, 0.1398077115963754987e-5, 1e-14,
       "eraP06e", "gam", status);
   vvd(phi, 0.4090864090837462602, 1e-14,
       "eraP06e", "phi", status);
   vvd(psi, 0.6664464807480920325e-3, 1e-14,
       "eraP06e", "psi", status);

}
