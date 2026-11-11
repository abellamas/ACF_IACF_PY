function [taxis, tauaxis, cor, normalizer, colindex, ncol] = correlogram(acf, int, tmax, runstep, yfilt)

dl = floor((int+tmax)*acf.fs);
noverlap = dl-floor(runstep*acf.fs);
ncol = fix((length(yfilt)-noverlap)/(dl-noverlap));
colindex = 1 + (0:(ncol-1))*(dl-noverlap);
rowindex = (1:dl)';
taxis = colindex./acf.fs;
taxis = taxis';

if length(acf.y) < (dl+colindex(ncol)-1)
    yfilt(dl+colindex(ncol)-1) = 0;
end

h = waitbar(0,'Calculating running NACF...');

dat = zeros(floor(dl),floor(ncol));
dat(:) = yfilt(rowindex(:,ones(1,ncol))+colindex(ones(dl,1),:)-1);
for j = 1:ncol
    dat(:,j) = dat(:,j)-mean(dat(:,j));
end

dat2 = dat;
dat2(floor(int*acf.fs):end,:) = 0;
cor2 = real(ifft(fft(dat).*conj(fft(dat2))));
cor2 = cor2(1:floor(tmax*acf.fs),:);
normalizer = zeros(floor(tmax*acf.fs),ncol);
n = 1;
for lag = 0
    tmp = dat(1:floor(int*acf.fs),:).*dat(1+lag:floor(int*acf.fs)+lag,:);
    Phi_tmp = sum(tmp);
    Phi_t = sum(tmp);
    normalizer(n,:) = (Phi_t.*Phi_tmp).^0.5;
    n = n+1;
end
for lag = 1:floor(tmax*acf.fs)-1
    Phi_tmp = Phi_tmp - dat(1+lag,:).^2 + dat(floor(int*acf.fs)+lag,:).^2;
    normalizer(n,:) = (Phi_t.*Phi_tmp).^0.5;
    n = n+1;
    
    waitbar(lag/floor(tmax*acf.fs))
    
end

cor2 = cor2./normalizer;
cor = cor2;
tauaxis = [0:size(cor,1)-1]'./acf.fs;

close (h)