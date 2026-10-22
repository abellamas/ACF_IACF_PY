function run_iacf(wavfile, outcsv, int, step, maxintdelay, usefilter)
% Replica el bucle de iacf_GUI.m (calculateiacf_Callback) SIN GUI, con las funciones originales de Sato
% (solo lectura). La carpeta de Sato se toma de la variable de entorno ACFIACF_SATO_DIR.
sato = getenv('ACFIACF_SATO_DIR');
if isempty(sato)
    error('Defini la variable de entorno ACFIACF_SATO_DIR (carpeta ACF_IACF del software de Sato).');
end
addpath(fullfile(sato,'iacf'));
iacf = struct();
[iacf.y0, iacf.fs] = audioread(wavfile);
iacf.y = cat(1, iacf.y0, zeros(round(iacf.fs*(int+step)), 2));   % iacf_GUI agrega ceros al final
if usefilter, iacf.y = afilter(iacf); end
rnn = (1:floor(step*iacf.fs):floor(length(iacf.y)/floor(step*iacf.fs))*floor(step*iacf.fs))';
runstep = length(rnn)-floor((int/step))-1;
R = zeros(runstep,4);
for z = 1:runstep
    trg = rnn(z);
    ccfplot = calculateiacf(iacf, trg, int);
    [IACC, tauiacc, wiacc] = iacffactor(iacf, ccfplot, maxintdelay);
    R(z,:) = [(z-1)*step IACC tauiacc wiacc];
end
T = array2table(R, 'VariableNames', {'time_s','iacc','tau_iacc_ms','w_iacc_ms'});
writetable(T, outcsv);
fprintf('%s: %d cuadros, fs=%d\n', wavfile, runstep, iacf.fs);
end
