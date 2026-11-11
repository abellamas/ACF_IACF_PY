function [tau1, phi1] = acffactor1(acf, tmax, maxtau1, mintau1, acfplot)

for i = 1:floor(tmax*acf.fs)
    if acfplot(i,2) < 0
        tg = i; break,
    end
end

if floor(mintau1*acf.fs) >= tg
    tg = floor(mintau1*acf.fs);
end

for i = 1:length(acfplot)
    acfplot2(i) = acfplot(i,2)*exp(-i/(0.01*acf.fs));
end

[~, i_tau] = max(acfplot2(tg:floor(maxtau1*acf.fs)));
tau1 = acfplot(i_tau+tg-1,1);
phi1 = acfplot(i_tau+tg-1,2);