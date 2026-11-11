function varargout = acftaue_GUI(varargin)
% ACFTAUE_GUI M-file for acftaue_GUI.fig, calculating running tau_e for
% given integration interval and running step.
%
% This program is suitable to analyze music signal whose tau_e ranges from
% a few tens of milliseconds to several hundred milliseconds. It is not
% suitable for speech, broadband noise, and impulsive sounds due to their
% shorter tau_e. It is also not suitable for tonal signal like isolated
% musical note due to its longer tau_e.
%
% A-weighting filter is first applied to the signal to approximately
% simulate the human ear sensitivity (Line 92).
%
% There is no trigger function to detect the beginning of the signal.
% Silence before the signal should be removed.
%
% It is recommended to check tau_e regression of every ACF frame. Once the
% slider bar is activated, the tau_e regression of each frame is indicated.
% Practical criterion of enough accurate regression is R > 0.85. If the
% regression is not appropriate, it can be revised by setting different
% Delta and taumax values.

% Last Modified by GUIDE v2.5 01-Jul-2017 13:51:53

% Begin initialization code - DO NOT EDIT
gui_Singleton = 1;
gui_State = struct('gui_Name',       mfilename, ...
    'gui_Singleton',  gui_Singleton, ...
    'gui_OpeningFcn', @acftaue_GUI_OpeningFcn, ...
    'gui_OutputFcn',  @acftaue_GUI_OutputFcn, ...
    'gui_LayoutFcn',  [] , ...
    'gui_Callback',   []);
if nargin && ischar(varargin{1})
    gui_State.gui_Callback = str2func(varargin{1});
end

if nargout
    [varargout{1:nargout}] = gui_mainfcn(gui_State, varargin{:});
else
    gui_mainfcn(gui_State, varargin{:});
end
% End initialization code - DO NOT EDIT

% --- Executes just before acftaue_GUI is made visible.
function acftaue_GUI_OpeningFcn(hObject, ~, handles, varargin)

cla(handles.waveform)
cla(handles.runningtaue)
cla(handles.taueplot)
set(handles.calculatetaue, 'Enable', 'off');
set(handles.exportresults, 'Enable', 'off');
set(handles.filename, 'string', '');
set(handles.playsound, 'Enable', 'off');
set(handles.stopsound, 'Enable', 'off');
set(handles.editint, 'Enable', 'off');
set(handles.editstep, 'Enable', 'off');
set(handles.slider1, 'Enable', 'off');
set(handles.editDelta, 'Enable', 'off');
set(handles.edittaumax, 'Enable', 'off');
set(handles.recalculatetaue, 'Enable', 'off');
set(handles.revisetaue, 'Enable', 'off');

handles.output = hObject;
guidata(hObject, handles);

% --- Outputs from this function are returned to the command line.
function varargout = acftaue_GUI_OutputFcn(~, ~, handles)
varargout{1} = handles.output;

% --- Executes on button press in selectfile.
function selectfile_Callback(hObject, ~, handles)

set(handles.editint, 'Enable', 'off');
set(handles.editstep, 'Enable', 'off');
set(handles.playsound, 'Enable', 'off');
set(handles.stopsound, 'Enable', 'off');
set(handles.filename, 'string', '');
set(handles.editDelta, 'Enable', 'off');
set(handles.edittaumax, 'Enable', 'off');

[fname,~] = uigetfile('*.wav','WAVE DATA');
[acf.y, acf.fs] = audioread(fname);
acf.file = fname;
acf.y = acf.y(:,1);
tv = (1:length(acf.y))'./acf.fs;

if exist('acftaue_iniparam.txt', 'file') == 0 % Initial parameters for the first run
    int = 0.05;   % Integration interval [s]
    runstep = 0.05;  % Running step [s]
    tmax = 0.2;   % Maximum delay range of ACF [s]
else
    fileID = fopen('acftaue_iniparam.txt'); % Atter the second run, previous setting is used
    iniparam = textscan(fileID, '%f\t%f\t%f');
    int = iniparam{1};
    runstep = iniparam{2};
    tmax = 0.2;
    fclose(fileID);
end

set(handles.filename, 'string', acf.file);
set(handles.editint,'Enable', 'on','string', int);
set(handles.editstep,'Enable', 'on','string', runstep);
set(handles.calculatetaue, 'Enable', 'on');
set(handles.exportresults, 'Enable', 'off');
set(handles.playsound, 'Enable', 'on');
set(handles.stopsound, 'Enable', 'on');
set(handles.slider1, 'Enable', 'off');
set(handles.recalculatetaue, 'Enable', 'off');
set(handles.revisetaue, 'Enable', 'off');

handles.acf = acf;
handles.tv = tv;
handles.int = int;
handles.runstep = runstep;
handles.tmax = tmax;

guidata(hObject, handles);

cla(handles.waveform)
cla(handles.runningtaue)
cla(handles.taueplot)

axes(handles.waveform);
plot(tv, acf.y, 'k');
axis([0 length(acf.y)/acf.fs -max(abs(acf.y)) max(abs(acf.y))])
ylabel('Amplitude')
xlabel('Time [s]')

function editint_Callback(~, ~, ~)
% --- Executes during object creation, after setting all properties.
function editint_CreateFcn(~, ~, ~)

function editstep_Callback(~, ~, ~)
% --- Executes during object creation, after setting all properties.
function editstep_CreateFcn(~, ~, ~)

% --- Executes on button press in calculatetaue.
function calculatetaue_Callback(hObject, ~, handles)

acf = handles.acf;
int = str2double(get(handles.editint,'string'));
runstep = str2double(get(handles.editstep,'string'));
tmax = handles.tmax;

cla(handles.runningtaue)
cla(handles.taueplot)
set(handles.slider1, 'Enable', 'off');
set(handles.editDelta, 'Enable', 'off');
set(handles.edittaumax, 'Enable', 'off');
set(handles.recalculatetaue, 'Enable', 'off');
set(handles.revisetaue, 'Enable', 'off');

elc = get(handles.elc,'Value');
aflt = get(handles.aflt,'Value');

if elc == 1
    yfilt = elcfilter(acf);
elseif aflt == 1
    yfilt = afilter(acf);
else
    yfilt = acf.y;
end

corgram = struct();

[corgram.taxis, corgram.tauaxis, corgram.cor, corgram.normalizer, corgram.colindex, corgram.ncol] = correlogram(acf, int, tmax, runstep, yfilt);

h = waitbar(0,'Calculating r-ACF parameters...');

taumax = 0.2;   % MODIFICADO (copia de Abel): inicializa taumax; en el original queda sin definir si Delta=0 en el 1er cuadro
RunningFactor = zeros(length(corgram.taxis),6);

for z = 1:length(corgram.taxis)
    
    acfplot = [corgram.tauaxis corgram.cor(:,z,:)];
    tauintabs = sum(abs(acfplot(:,2)));
    [taue, corr, Delta] = calculatetaue(acf, acfplot);
    
    if Delta ~= 0
        if Delta <= 0.01
            taumax = 10*Delta;
        else taumax = 0.2;
        end
    end
    
    RunningFactor(z,:)=[(z-1)*runstep taue corr Delta taumax tauintabs];
    
    waitbar(z/length(corgram.taxis))
    
end

RunningFactor(z,:)=[(z-1)*runstep taue corr Delta taumax tauintabs];

close(h)

%% Graphics

if min(RunningFactor(:,2)) < 10
    lowerrange = 1;
else lowerrange = 10;
end

axes(handles.runningtaue)
semilogy(RunningFactor(:,1), RunningFactor(:,2),'k');
xlabel('Time [s]')
ylabel('\tau_e [ms]')
% MODIFICADO (copia de Abel): eje vertical automatico; el original lo fijaba en [lowerrange 1000] ms
vtaue = RunningFactor(isfinite(RunningFactor(:,2)) & RunningFactor(:,2) > 0, 2);
if isempty(vtaue), vtaue = [1 1000]; end
lowerrange = min(lowerrange, 10^floor(log10(min(vtaue))));
axis([0 length(acf.y)/acf.fs lowerrange max(1000, 10^ceil(log10(max(vtaue))))])
grid on

set(handles.exportresults, 'Enable', 'on');
set(handles.slider1, 'Enable', 'on');

axes(handles.taueplot)
plot(1000*acfplot(:,1), 10*log10(abs(acfplot(:,2))),'k');
ylabel('10 log_1_0 | \phi(\tau) | [dB]')
axis([0 tmax*1000 -15 0])
grid on

handles.yfilt = yfilt;
handles.corgram = corgram;
handles.tauintabs = tauintabs;
handles.RunningFactor = RunningFactor;
handles.lowerrange = lowerrange;

fileID = fopen('acftaue_iniparam.txt','w');
fprintf(fileID,'%g\t%g', [int runstep]);
fclose(fileID);

guidata(hObject, handles);

set(handles.slider1, 'max', length(corgram.taxis), 'min', 1, 'SliderStep', [1/length(corgram.taxis) 10/length(corgram.taxis)], 'value', length(corgram.taxis));

% --- Executes on slider movement.
function slider1_Callback(hObject, ~, handles)

set(handles.editDelta, 'Enable', 'on');
set(handles.edittaumax, 'Enable', 'on');
set(handles.recalculatetaue, 'Enable', 'on');
set(handles.revisetaue, 'Enable', 'off');

acf = handles.acf;
yfilt = handles.yfilt;
int = str2double(get(handles.editint,'string'));
tmax = handles.tmax;
corgram = handles.corgram;
RunningFactor = handles.RunningFactor;

z = floor(get(hObject,'value'));

acfplot = [corgram.tauaxis corgram.cor(:,z,:)];
lgacfplot = [corgram.tauaxis 10*log10(abs(acfplot(:,2)))];

[~, ~, Delta] = calculatetaue(acf, acfplot);

if Delta ~= 0
    if Delta <= 0.01
        taumax = 10*Delta;
    else taumax = 0.2;
    end

    forend = floor(taumax/Delta);
    [~, ~, rr, reg0] = regpoints(acf, lgacfplot, Delta, forend);
    
    taue_x = 0:100:0.2*acf.fs;
    taue_y = reg0(1,1)*taue_x/1000+reg0(1,2);
    
end

axes(handles.taueplot)
if Delta ~= 0
    plot(1000*lgacfplot(:,1), lgacfplot(:,2),'k', rr(:,1)*1000, rr(:,2),'r.', taue_x, taue_y,'r:');
else
    plot(1000*lgacfplot(:,1), lgacfplot(:,2),'k');
end
title(['Time: ', num2str(RunningFactor(z,1),4), ' s;   \tau_e: ', num2str(RunningFactor(z,2),3), ' ms (R = ', num2str(RunningFactor(z,3),3),')'])
ylabel('10 log_1_0 | \phi(\tau) | [dB]')
axis([0 tmax*1000 -15 0]);
grid on

set(handles.editDelta,'string', Delta);
set(handles.edittaumax,'string', taumax);
handles.z = z;

clear p_taue ii r_taue reg0 Delta taumax handles.Delta handles.taumax

guidata(hObject, handles);

% --- Executes during object creation, after setting all properties.
function slider1_CreateFcn(~, ~, ~)

function editDelta_Callback(~, ~, ~)

% --- Executes during object creation, after setting all properties.
function editDelta_CreateFcn(~, ~, ~)

function edittaumax_Callback(~, ~, ~)

% --- Executes during object creation, after setting all properties.
function edittaumax_CreateFcn(~, ~, ~)

% --- Executes on button press in recalculatetaue.
function recalculatetaue_Callback(hObject, ~, handles)

clear Delta taumax handles.Delta handles.taumax

acf = handles.acf;
corgram = handles.corgram;
z = handles.z;
yfilt = handles.yfilt;
int = str2double(get(handles.editint,'string'));
step = str2double(get(handles.editstep,'string'));
Delta = str2double(get(handles.editDelta,'string'));
taumax = str2double(get(handles.edittaumax,'string'));
tauintabs = handles.tauintabs;

if taumax > 0.2
    warndlg(sprintf('Please set a shorter taumax (< 200 ms)'));
    return
end

if Delta > 0.05
    warndlg(sprintf('Please set a shorter Delta (< 50 ms)'));
    return
end

if floor(taumax/Delta) < 4
    warndlg(sprintf('Please set a shorter Delta'));
    return
end

cla(handles.taueplot)

lgacfplot =  [corgram.tauaxis 10*log10(abs(corgram.cor(:,z,:)))];
forend = floor(taumax/Delta);

[taue, cor, rr, reg0] = regpoints(acf, lgacfplot, Delta, forend);

taue_x = 0:100:0.2*acf.fs;
taue_y = reg0(1,1)*taue_x/1000+reg0(1,2);

axes(handles.taueplot)
plot(1000*lgacfplot(:,1), lgacfplot(:,2),'k', rr(:,1)*1000, rr(:,2),'r.', taue_x, taue_y,'r:');
title(['Time: ', num2str((z-1)*step, 4), ' s;   \tau_e: ', num2str(taue,3), ' ms (R = ', num2str(cor(1,2),3),')'])
xlabel('Delay [ms]');
ylabel('10 log_1_0 | \phi(\tau) | [dB]')
axis([0 200 -15 0]);
grid on

set(handles.revisetaue, 'Enable', 'on');

handles.revisedRunningFactor = [taue cor(1,2) Delta taumax tauintabs];

clear p_taue ii r_taue reg0

guidata(hObject, handles);

% --- Executes on button press in revisetaue.
function revisetaue_Callback(hObject, ~, handles)

acf = handles.acf;
corgram = handles.corgram;
lowerrange = handles.lowerrange;
RunningFactor = handles.RunningFactor;
revisedRunningFactor = handles.revisedRunningFactor;
z = handles.z;

RunningFactor(z, 2:end) = revisedRunningFactor;

helpdlg('The value was revised.', 'Data revised')

handles.RunningFactor = RunningFactor;

guidata(hObject, handles);

% --- Executes on button press in exportresults.
function exportresults_Callback(~, ~, handles)

acf = handles.acf;
int = str2double(get(handles.editint,'string'))*1000;
RunningFactor = handles.RunningFactor;

exportXLStaue(acf, int, RunningFactor)

% --- Executes on button press in playsound.
function playsound_Callback(~, ~, handles)

acf = handles.acf;

sound(acf.y, acf.fs);

% --- Executes on button press in stopsound.
function stopsound_Callback(~, ~, ~)

clear sound

% --- Executes on button press in playsegment.
function playsegment_Callback(~, ~, handles)

acf = handles.acf;
y = acf.y./max(acf.y);
int = handles.int;
corgram = handles.corgram;

sound(y(corgram.colindex(corgram.ncol):corgram.colindex(corgram.ncol)+floor(int*acf.fs)), acf.fs);