static void t_nut80(int *status)
/*
**  - - - - - - - -
**   t _ n u t 8 0
**  - - - - - - - -
**
**  Test eraNut80 function.
**
**  Returned:
**     status    int         FALSE = success, TRUE = fail
**
**  Called:  eraNut80, vvd
**
**  This revision:  2013 August 7
*/
{
   double dpsi, deps;


   eraNut80(2400000.5, 53736.0, &dpsi, &deps);

   vvd(dpsi, -0.9643658353226563966e-5, 1e-13,
       "eraNut80", "dpsi", status);
   vvd(deps,  0.4060051006879713322e-4, 1e-13,
       "eraNut80", "deps", status);

}
