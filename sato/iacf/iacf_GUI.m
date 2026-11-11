function varargout = iacf_GUI(varargin)
% IACF_GUI M-file for iacf_GUI.fig, calculating running interaural
% cross-correlation and its parameters.
%
% Binaural signal should be analyzed. The calculation result of stereo
% (not binaural) signal does not make sense.
%
% "Maximum interaural delay (in ms)" changes the range to detect IACC and
% its interaural time delay, tau_IACC.
%
%
% Last Modified by GUIDE v2.5 28-Apr-2017 15:16:10

% Begin initialization code - DO NOT EDIT
gui_Singleton = 1;
gui_State = struct('gui_Name',       mfilename, ...
    'gui_Singleton',  gui_Singleton, ...
    'gui_OpeningFcn', @iacf_GUI_OpeningFcn, ...
    'gui_OutputFcn',  @iacf_GUI_OutputFcn, ...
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

% --- Executes just before iacf_GUI is made visible.
function iacf_GUI_OpeningFcn(hObject, ~, handles, varargin)

cla(handles.waveformL)
cla(handles.waveformR)
cla(handles.runningiacfparameter)
cla(handles.iacfplot)
set(handles.calculateiacf, 'Enable', 'off');
set(handles.exportresults, 'Enable', 'off');
set(handles.filename, 'string', '');
set(handles.texttime, 'string', 'Time: ');
set(handles.textiacc, 'string', 'IACC: ');
set(handles.texttiacc, 'string', 'tau_IACC: ');
set(handles.textwiacc, 'string', 'W_IACC: ');
set(handles.editint, 'Enable', 'off');
set(handles.editstep, 'Enable', 'off');
set(handles.editmaxdelay, 'Enable', 'off');
set(handles.afilter, 'Enable', 'on', 'Value', (1.0) );
set(handles.IACC, 'Enable', 'off');
set(handles.tIACC, 'Enable', 'off');
set(handles.WIACC, 'Enable', 'off');
set(handles.slider1, 'Enable', 'off');

handles.output = hObject;
guidata(hObject, handles);

% --- Outputs from this function are returned to the command line.
function varargout = iacf_GUI_OutputFcn(~, ~, handles)
varargout{1} = handles.output;

% --- Executes on button press in afilter.
function afilter_Callback(~, ~, ~)

% --- Executes on button press in loadfile.
function loadfile_Callback(hObject, ~, handles)

cla(handles.waveformL)
cla(handles.waveformR)
cla(handles.runningiacfparameter)
cla(handles.iacfplot)

set(handles.editint, 'Enable', 'off');
set(handles.editstep, 'Enable', 'off');
set(handles.editmaxdelay, 'Enable', 'off');
set(handles.filename, 'string', '');
set(handles.IACC, 'Enable', 'off');
set(handles.tIACC, 'Enable', 'off');
set(handles.WIACC, 'Enable', 'off');

iacf = struct();

[fname,~] = uigetfile('*.wav','WAVE DATA');
[iacf.y0, iacf.fs] = audioread(fname);
iacf.file = fname;
tv = (1:length(iacf.y0))'./iacf.fs;

D = size(iacf.y0);
if D(2) == 1
    warndlg(sprintf('Monaural signal cannot be analyzed'));
    return
end

set(handles.filename, 'string', iacf.file);

if exist('iacf_iniparam.txt', 'file') == 0 % Initial parameters for the first run
    int = 1.0;       % Integration interval [s]
    step = 0.1;      % Running step [s]
    maxintdelay = 1; % Maximum interaural delay time [ms]
else
    fileID = fopen('iacf_iniparam.txt'); % Atter the second run, previous setting is used
    iniparam = textscan(fileID, '%f\t%f\t%f');
    int = iniparam{1};
    step = iniparam{2};
    maxintdelay = iniparam{3};
    fclose(fileID);
end

set(handles.editint,'Enable', 'on','string', int);
set(handles.editstep,'Enable', 'on','string', step);
set(handles.editmaxdelay,'Enable', 'on','string', maxintdelay);
set(handles.calculateiacf, 'Enable', 'on');
set(handles.exportresults, 'Enable', 'off');
set(handles.IACC, 'Enable', 'off');
set(handles.tIACC, 'Enable', 'off');
set(handles.WIACC, 'Enable', 'off');
set(handles.slider1, 'Enable', 'off');

axes(handles.waveformL);
plot(tv, iacf.y0(:,1), 'k');
axis([0 length(iacf.y0)/iacf.fs -max(abs(iacf.y0(:,1))) max(abs(iacf.y0(:,1)))])
ylabel('L')

axes(handles.waveformR);
plot(tv, iacf.y0(:,2), 'k');
axis([0 length(iacf.y0)/iacf.fs -max(abs(iacf.y0(:,2))) max(abs(iacf.y0(:,2)))])
ylabel('R')
xlabel('Time [s]')

handles.iacf = iacf;
handles.int = int;
handles.step = step;
handles.maxintdelay = maxintdelay;

guidata(hObject, handles);

% --- Executes on button press in calculateiacf.
function calculateiacf_Callback(hObject, ~, handles)

int = str2double(get(handles.editint,'string'));
step = str2double(get(handles.editstep,'string'));
maxintdelay = str2double(get(handles.editmaxdelay,'string'));

iacf = handles.iacf;

iacf.y = cat(1, iacf.y0, zeros(round(iacf.fs*(int+step)), 2) );
tv = (1:length(iacf.y))'./iacf.fs;

aflt = get(handles.afilter, 'Value');

if aflt == 1
    iacf.y = afilter(iacf);   % A-weighting filter
end

rnn = (1:floor(step*iacf.fs):floor(length(iacf.y)/floor(step*iacf.fs))*floor(step*iacf.fs))';
runstep = length(rnn)-floor((int/step))-1;

if maxintdelay >= 10
    warndlg(sprintf('Please set a shorter maximum interaural delay'));
    return
end

if step*iacf.fs >= (length(iacf.y)-floor(0.2*iacf.fs))/2
    warndlg(sprintf('Please set a shorter running step'));
    return
end

if int*iacf.fs >= length(iacf.y)-floor(0.2*iacf.fs)
    warndlg(sprintf('Please set a shorter integration interval'));
    return
end

if runstep < 2
    warndlg(sprintf('Please set a shorter integration interval'));
    return
end

cla(handles.runningiacfparameter)
cla(handles.iacfplot)
set(handles.IACC, 'Enable', 'off');
set(handles.tIACC, 'Enable', 'off');
set(handles.WIACC, 'Enable', 'off');
set(handles.slider1, 'Enable', 'off');

h = waitbar(0,'Now calculating...');

RunningFactor = zeros(runstep,4);

for z= 1:runstep
    trg = rnn(z);
    
    ccfplot = calculateiacf(iacf, trg, int);
    [IACC, tauiacc, wiacc] = iacffactor(iacf, ccfplot, maxintdelay);
    RunningFactor(z,:) = [(z-1)*step IACC tauiacc wiacc];
    
    waitbar(z/runstep)
    
end

close (h)

RunningFactor(z,:)=[(z-1)*step IACC tauiacc wiacc];

handles.RunningFactor = RunningFactor;

axes(handles.runningiacfparameter)
plot(RunningFactor(:,1), RunningFactor(:,2),'k');
xlabel('Time [s]')
ylabel('IACC')
axis([0 length(iacf.y)/iacf.fs 0 1])
grid on

set(handles.IACC, 'Enable', 'on','Value', (1.0));
set(handles.tIACC, 'Enable', 'on');
set(handles.WIACC, 'Enable', 'on');
set(handles.exportresults, 'Enable', 'on');
set(handles.slider1, 'Enable', 'on');

set(handles.texttime, 'string', ['Time: ', num2str(RunningFactor(z,1),4), ' s']);
set(handles.textiacc, 'string', ['IACC: ', num2str(RunningFactor(z,2),2)]);
set(handles.texttiacc, 'string', ['tau_IACC: ', num2str(RunningFactor(z,3),2), ' ms']);
set(handles.textwiacc, 'string', ['W_IACC: ', num2str(RunningFactor(z,4),2), ' ms']);

axes(handles.iacfplot)
plot(ccfplot(:,1), ccfplot(:,2),'k', tauiacc, IACC,'r.', [tauiacc+0.5*wiacc, tauiacc+0.5*wiacc], [-1, 1],'r:', [tauiacc-0.5*wiacc, tauiacc-0.5*wiacc], [-1, 1],'r:');
xlabel('Delay [ms]')
ylabel('\phi_l_r(\tau)')
axis([-ceil(maxintdelay) ceil(maxintdelay) -1 1])
grid on

handles.iacf = iacf;
handles.rnn = rnn;
handles.runstep = runstep;
handles.RunningFactor = RunningFactor;

fileID = fopen('iacf_iniparam.txt','w');
fprintf(fileID,'%g\t%g\t%g', [int step maxintdelay]);
fclose(fileID);

set(handles.slider1, 'max', runstep, 'min', 1, 'SliderStep', [1/runstep 10/runstep], 'value', runstep);

guidata(hObject, handles);

function editint_Callback(~, ~, ~)

% --- Executes during object creation, after setting all properties.
function editint_CreateFcn(~, ~, ~)

function editstep_Callback(~, ~, ~)

% --- Executes during object creation, after setting all properties.
function editstep_CreateFcn(~, ~, ~)

function editmaxdelay_Callback(~, ~, ~)

% --- Executes during object creation, after setting all properties.
function editmaxdelay_CreateFcn(~, ~, ~)

% --- Executes when selected object is changed in selectparameter.
function selectparameter_SelectionChangeFcn(hObject, ~, handles)

iacf = handles.iacf;
maxintdelay = str2double(get(handles.editmaxdelay,'string'));
RunningFactor = handles.RunningFactor;

selection1 = get(handles.selectparameter,'SelectedObject');

switch get(selection1,'Tag')
    
    case 'IACC'
        axes(handles.runningiacfparameter)
        plot(RunningFactor(:,1), RunningFactor(:,2),'k');
        xlabel('Time [s]')
        ylabel('IACC')
        axis([0 floor(length(iacf.y)/iacf.fs) 0 1])
        grid on
    case 'tIACC'
        axes(handles.runningiacfparameter);
        plot(RunningFactor(:,1), RunningFactor(:,3),'k');
        xlabel('Time [s]')
        ylabel('\tau_I_A_C_C [ms]')
        axis([0 floor(length(iacf.y)/iacf.fs) -ceil(maxintdelay) ceil(maxintdelay)])
        grid on
    case 'WIACC'
        axes(handles.runningiacfparameter);
        plot(RunningFactor(:,1), RunningFactor(:,4),'k');
        xlabel('Time [s]')
        ylabel('W_I_A_C_C [ms]')
        
        axis([0 floor(length(iacf.y)/iacf.fs) 0 ceil(max(RunningFactor(:,4)))])
        grid on
end

guidata(hObject, handles);

% --- Executes on slider movement.
function slider1_Callback(hObject, ~, handles)

runstep = floor(get(hObject,'value'));

iacf = handles.iacf;
int = str2double(get(handles.editint,'string'));
maxintdelay = str2double(get(handles.editmaxdelay,'string'));
RunningFactor = handles.RunningFactor;
rnn = handles.rnn;

z = runstep;
trg = rnn(z);

ccfplot = calculateiacf(iacf, trg, int);

[IACC, tauiacc, wiacc] = iacffactor(iacf, ccfplot, maxintdelay);

set(handles.texttime, 'string', ['Time: ', num2str(RunningFactor(z,1),4), ' s']);
set(handles.textiacc, 'string', ['IACC: ', num2str(RunningFactor(z,2),2)]);
set(handles.texttiacc, 'string', ['tau_IACC: ', num2str(RunningFactor(z,3),2), ' ms']);
set(handles.textwiacc, 'string', ['W_IACC: ', num2str(RunningFactor(z,4),2), ' ms']);

axes(handles.iacfplot)
plot(ccfplot(:,1), ccfplot(:,2),'k', tauiacc, IACC,'r.', [tauiacc+0.5*wiacc, tauiacc+0.5*wiacc], [-1, 1],'r:', [tauiacc-0.5*wiacc, tauiacc-0.5*wiacc], [-1, 1],'r:');
xlabel('Delay [ms]');
ylabel('\phi_l_r(\tau)')
axis([-ceil(maxintdelay) ceil(maxintdelay) -1 1]);
grid on

handles.runstep = runstep;

guidata(hObject, handles);

% --- Executes during object creation, after setting all properties.
function slider1_CreateFcn(~, ~, ~)

% --- Executes on button press in exportresults.
function exportresults_Callback(~, ~, handles)

RunningFactor = handles.RunningFactor;
iacf = handles.iacf;
int = str2double(get(handles.editint,'string'))*1000;
step = handles.step;

exportXLSiacf(iacf, int, RunningFactor)
