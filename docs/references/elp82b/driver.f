      program drv
      implicit double precision (a-h,o-z)
      dimension r(3)
      read (*,*) n
      do i=1,n
         read (*,*) tjj
         call ELP82B_1 (tjj,0.d0,10,r,ierr)
         write (*,'(f18.6,3(1x,es25.16e3),i3)') tjj,r(1),r(2),r(3),ierr
      enddo
      end
