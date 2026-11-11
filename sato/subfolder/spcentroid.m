function y = spcentroid(acf, int, tmax, yfilt, z, colindex)

    trg = colindex(z);
    data0 = yfilt(trg:trg+floor((int+tmax)*acf.fs)-1,1);
    data0(:) = data0(:)-mean(data0);
    data0 = data0(1:floor(int*acf.fs),1);
    [Pxx,f] = pwelch(data0,[],[],[],acf.fs);
    y = sum(f(2:length(f)).*Pxx(2:length(Pxx)))/sum(Pxx(2:length(Pxx)));