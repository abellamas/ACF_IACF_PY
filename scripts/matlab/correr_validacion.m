% Corre el software de Sato (MATLAB, sin GUI) sobre los estimulos del repo y guarda los resultados en
% tests/referencia_matlab/ (los usa tests/test_matlab_reference.py). Uso, desde la carpeta scripts/matlab:
%     (PowerShell)  $env:ACFIACF_SATO_DIR = "<ruta>\Software Sato\ACF_IACF"
%                   matlab -batch "correr_validacion"
% Solo lectura sobre la carpeta de Sato. Requiere Signal Processing Toolbox (bilinear, pwelch).
% Parametros: ACF 2T = 1 s, tau_max = 0.2 s, paso 0.1 s, filtro A; IACF 2T = 1 s, paso 0.1 s, +-1 ms.
repo = fullfile(fileparts(fileparts(pwd)), 'data');
outd = fullfile(fileparts(fileparts(pwd)), 'tests', 'referencia_matlab');
d = dir(fullfile(repo,'estimulos','acf_*.wav'));
for k = 1:numel(d)
    f = fullfile(d(k).folder, d(k).name);
    run_acf(f, fullfile(outd, [erase(d(k).name,'.wav') '_ML.csv']), 1.0, 0.2, 0.1, 0.02, 0, 0.5, true);
end
% tau_max = 0.2 s es obligatorio para tau_e: con 0.1 s, regpoints.m falla (Index exceeds array bounds)
f = fullfile(repo,'estimulo_fausto','IRN_base2_pert32.wav');
run_acf(f, fullfile(outd,'IRN_tmax200_ML.csv'), 0.05, 0.2, 0.01, 0.02, 0, 0.5, true);
d = dir(fullfile(repo,'estimulos','iacf_*.wav'));
for k = 1:numel(d)
    f = fullfile(d(k).folder, d(k).name);
    run_iacf(f, fullfile(outd, [erase(d(k).name,'.wav') '_ML.csv']), 1.0, 0.1, 1.0, true);
end
disp('LISTO');
