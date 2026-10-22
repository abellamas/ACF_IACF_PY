function run_acf(wavfile, outcsv, int, tmax, runstep, maxtau1, mintau1, defwphi0, usefilter)
% Replica el bucle de acfGUI.m (calculaterACF_Callback) + calculatetaue (acftaue_GUI) SIN GUI,
% llamando a las funciones originales de Sato tal cual (solo lectura: no se modifica su carpeta).
% La carpeta de Sato se toma de la variable de entorno ACFIACF_SATO_DIR.
sato = getenv('ACFIACF_SATO_DIR');
if isempty(sato)
    error('Defini la variable de entorno ACFIACF_SATO_DIR (carpeta ACF_IACF del software de Sato).');
end
addpath(fullfile(sato,'subfolder'));
acf = struct();
[acf.y, acf.fs] = audioread(wavfile);   % audioread normaliza a [-1,1] sin importar los bits
acf.file = wavfile;
acf.y = acf.y(:,1);
if usefilter, yfilt = afilter(acf); else, yfilt = acf.y; end
[taxis, tauaxis, cor, normalizer, colindex, ncol] = correlogram(acf, int, tmax, runstep, yfilt);
n = length(taxis);
R = zeros(n, 19);
for z = 1:n
    acfplot = [tauaxis cor(:,z,:)];
    Phi0 = 10*log10(normalizer(1,z,:));
    [tau1, phi1] = acffactor1(acf, tmax, maxtau1, mintau1, acfplot);
    [width, width2] = acffactor2(acf, tmax, defwphi0, acfplot);
    centlin = spcentroid(acf, int, tmax, yfilt, z, colindex);
    try
        [taue, corr, Delta] = calculatetaue(acf, acfplot);
    catch
        taue = NaN; corr = NaN; Delta = NaN;   % p. ej. regpoints.m falla si tau_max < 0.2 s
    end
    R(z,:) = [z (z-1)*runstep Phi0 tau1*1000 phi1 2*width*1000 centlin width2(5) taue corr Delta width2(1:4) width2(6:9)];
end
T = array2table(R, 'VariableNames', {'z','time_s','phi0_db','tau1_ms','phi1','wphi0_ms','centroid_hz','w05_check','taue_raw','taue_R','delta_s','w01','w02','w03','w04','w06','w07','w08','w09'});
writetable(T, outcsv);
fprintf('%s: %d cuadros, fs=%d\n', wavfile, n, acf.fs);
end
