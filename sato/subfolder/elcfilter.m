% function y = elcfilter(x, acf.fs)
function y = elcfilter(acf)

%     acf.y = handles.acf.y;
%     acf.fs = handles.acf.fs;
    f1 = [ 20 25 30 35 40 45 50 55 60 70 80 90 100 125 150 177 200 250 300 350 400 450 500 550 600 700 800 900 1000 1500 2000 2500 2828 3000 3500 4000 4500 5000 5500 6000 7000 8000 9000 10000 12748 15000];
    ELC = [ 31.8 26 21.7 18.8 17.2 15.4 14 12.6 11.6 10.6 9.2 8.2 7.7 6.7 5.3 4.6 3.9 2.9 2.7 2.3 2.2 2.3 2.5 2.7 2.9 3.4 3.9 3.9 3.9 2.7 0.9 -1.3 -2.5 -3.2 -4.4 -4.1 -2.5 -0.5 2 5 10.2 15 17 15.5 11 22];
    frqNpnts = (0:1024-1)'/1024 * acf.fs/2;
    Taper = hanning(200/10*2)';
    CrctdB = spline(f1', ELC', frqNpnts);
    CrctLinPwr = 10.^(-CrctdB/10);  % in Linear Power
    crct = sqrt(CrctLinPwr);
    FIRCoef = firpm( fix(200/16000*acf.fs),  frqNpnts/acf.fs*2,  crct);  % even number only
    Win = [Taper(1:20) ones(1,length(FIRCoef)-20*2) Taper(20+1:20*2)];
    FIRCoef = Win.*FIRCoef;
    y = filter(FIRCoef, 1, acf.y);