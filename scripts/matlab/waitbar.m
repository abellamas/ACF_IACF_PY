function h = waitbar(varargin)
% Sustituto mudo de waitbar (no modifica el software de Sato): evita abrir ventanas en modo batch.
% Sato llama a waitbar dentro de correlogram.m; como esta carpeta va primero en el path, se usa esta.
h = [];
end
