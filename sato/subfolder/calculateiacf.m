function [ccfplot] = calculateiacf(iacf, trg, int)

    data0_L = iacf.y(trg:trg+floor((int+0.01)*iacf.fs)-1,1);
    data0_L(:) = data0_L(:)-mean(data0_L);
    data1_L = cat(1,data0_L(1:floor(int*iacf.fs)), zeros(size(data0_L(floor(int*iacf.fs)+1:end))));
    data_L = [data1_L data0_L];
    FFT_L = fft(data_L);
    CONJ_L = conj(FFT_L(:,2));
    
    data0_R = iacf.y(trg:trg+floor((int+0.01)*iacf.fs)-1,2);
    data0_R(:) = data0_R(:)-mean(data0_L);
    data1_R = cat(1,data0_R(1:floor(int*iacf.fs)-1), zeros(size(data0_R(floor(int*iacf.fs):end))));
    data_R = [data1_R data0_R];
    FFT_R = fft(data_R);
    CONJ_R = conj(FFT_R(:,2));
    
    data = [CONJ_L(:,1).*FFT_L(:,1) CONJ_R(:,1).*FFT_R(:,1) CONJ_L(:,1).*FFT_R(:,1) CONJ_R(:,1).*FFT_L(:,1)];
    IFFT = ifft(data);
    ACF = real(IFFT(:,1:2));
    
    nrm = sqrt(ACF(1,1).*ACF(1,2));
    lftplt = cat(2, (0:-1000/iacf.fs:floor((-1.0*0.01*iacf.fs+1)*1000)/iacf.fs)', real(IFFT(1:floor(1.0*0.01*iacf.fs),3))./nrm);
    rgtplt = cat(2, (1000/iacf.fs:1000/iacf.fs:round(1.0*0.01*iacf.fs-1)*1000/iacf.fs)', real(IFFT(2:round(1.0*0.01*iacf.fs),4))./nrm);
    ccfplot = cat(1, flipud(lftplt), rgtplt);