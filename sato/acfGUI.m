function varargout = acfGUI(varargin)
% ACFGUI    Calculating the ACF parameters of a .wav format signal
%
% When the signal is two channel, ACF factors of the first channel is
% calculated.

% Begin initialization code - DO NOT EDIT
gui_Singleton = 1;
gui_State = struct('gui_Name',       mfilename, ...
    'gui_Singleton',  gui_Singleton, ...
    'gui_OpeningFcn', @acfGUI_OpeningFcn, ...
    'gui_OutputFcn',  @acfGUI_OutputFcn, ...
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

function acfGUI_OpeningFcn(hObject, ~, handles, varargin)
handles.output = hObject;
guidata(hObject, handles);

function varargout = acfGUI_OutputFcn(~, ~, handles)
varargout{1} = handles.output;

% --------------------------------------------------------------------
function loadfile_Callback(hObject, ~, handles)

acf = struct();

[fname,~] = uigetfile('*.wav','select wave file');
[acf.y, acf.fs] = audioread(fname);
acf.file = fname;
acf.y = acf.y(:,1);
tv = (1:length(acf.y))'./acf.fs;

if exist('acf_iniparam.txt', 'file') == 0 % Initial parameters for the first run
    int = 1.0;      % Integration interval [s]
    runstep = 0.1;  % Running step [s]
    tmax = 0.05;    % Maximum delay range of ACF [s]
    maxtau1 = 0.02; % Upper limit of tau1 detection [s]
    mintau1 = 0;    % Lower limit of tau1 detection [s]
    defwphi0 = 0.5; % Definition for Wphi(0)
else
    fileID = fopen('acf_iniparam.txt'); % After the second run, previous setting is used
    iniparam = textscan(fileID, '%f\t%f\t%f\t%f\t%f\t%f');
    int = iniparam{1};
    runstep = iniparam{2};
    tmax = iniparam{3};
    maxtau1 = iniparam{4};
    mintau1 = iniparam{5};
    defwphi0 = iniparam{6};
    fclose(fileID);
end

set(handles.text1, 'string', acf.file);
set(handles.twot, 'string', int);
set(handles.rstep, 'string', runstep);
set(handles.taumax, 'string', tmax);
set(handles.maximumtau1, 'string', maxtau1);
set(handles.minimumtau1, 'string', mintau1);
set(handles.defforwphi0, 'string', defwphi0);

handles.acf = acf;
handles.int = int;
handles.tmax = tmax;
handles.runstep = runstep;
handles.maxtau1 = maxtau1;
handles.mintau1 = mintau1;
handles.defwphi0 = defwphi0;

guidata(hObject, handles);

cla(handles.waveform)
cla(handles.correlogram)
cla(handles.acffactor)
cla(handles.runningacf1)
cla(handles.runningacf2)
set(handles.radiobuttonphi0, 'Value', 0.0);
set(handles.radiobuttontau1, 'Value', 0.0);
set(handles.radiobuttonphi1, 'Value', 0.0);
set(handles.radiobuttonwphi0, 'Value', 0.0);
set(handles.edit14, 'Enable', 'off')
set(handles.edit15, 'Enable', 'off')
clear handles.acf.file handles.acf.y handles.fs handles.int handles.tmax handles.runstep handles.maximumtau1

axes(handles.waveform);
plot(tv, acf.y, 'k');
axis([0 length(acf.y)/acf.fs -1 1])
xlabel('Time [s]')

% --------------------------------------------------------------------
function twot_Callback(hObject, ~, handles)

clear handles.int int
int = str2double(get(handles.twot,'string'));

handles.int = int;
guidata(hObject, handles);

% --- Executes during object creation, after setting all properties.
function twot_CreateFcn(~, ~, ~)

% --------------------------------------------------------------------
function taumax_Callback(hObject, ~, handles)

clear handles.tmax tmax
tmax = str2double(get(handles.taumax,'string'));

handles.tmax = tmax;
guidata(hObject, handles);

% --- Executes during object creation, after setting all properties.
function taumax_CreateFcn(~, ~, ~)

% --------------------------------------------------------------------
function rstep_Callback(hObject, ~, handles)

clear handles.rstep handles.runstep runstep
runstep = str2double(get(handles.rstep,'string'));

handles.runstep = runstep;
guidata(hObject, handles);

% --- Executes during object creation, after setting all properties.
function rstep_CreateFcn(~, ~, ~)

% --------------------------------------------------------------------
function maximumtau1_Callback(hObject, ~, handles)

clear handles.maximumtau1 haldles.maxtau1 maxtau1
maxtau1 = str2double(get(handles.maximumtau1,'string'));

handles.maxtau1 = maxtau1;
guidata(hObject, handles);

% --- Executes during object creation, after setting all properties.
function maximumtau1_CreateFcn(~, ~, ~)


function minimumtau1_Callback(hObject, ~, handles)
clear handles.minimumtau1 haldles.mintau1 mintau1
mintau1 = str2double(get(handles.minimumtau1,'string'));

handles.mintau1 = mintau1;
guidata(hObject, handles);

% --- Executes during object creation, after setting all properties.
function minimumtau1_CreateFcn(~, ~, ~)


function defforwphi0_Callback(hObject, ~, handles)
clear handles.defforwphi0 haldles.defwphi0 defwphi0
defwphi0 = str2double(get(handles.defforwphi0,'string'));

handles.defwphi0 = defwphi0;
guidata(hObject, handles);

% --- Executes during object creation, after setting all properties.
function defforwphi0_CreateFcn(~, ~, ~)

% --------------------------------------------------------------------
function calculaterACF_Callback(hObject, eventdata, handles)

twot_Callback(hObject, eventdata, handles)
rstep_Callback(hObject, eventdata, handles)
taumax_Callback(hObject, eventdata, handles)

set(handles.radiobuttonphi0, 'Value', 0.0);
set(handles.radiobuttontau1, 'Value', 0.0);
set(handles.radiobuttonphi1, 'Value', 0.0);
set(handles.radiobuttonwphi0, 'Value', 0.0);

acf = handles.acf;
int = handles.int;
tmax = handles.tmax;
runstep = handles.runstep;
maxtau1 = handles.maxtau1;
mintau1 = handles.mintau1;
defwphi0 = handles.defwphi0;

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

RunningFactor = zeros(length(corgram.taxis),17);

for z = 1:length(corgram.taxis)
    
    acfplot = [corgram.tauaxis corgram.cor(:,z,:)];
    Phi0 = 10*log10(corgram.normalizer(1,z,:));
    [tau1, phi1] = acffactor1(acf, tmax, maxtau1, mintau1, acfplot);
    [width, width2] = acffactor2(acf, tmax, defwphi0, acfplot);
    centlin = spcentroid(acf, int, tmax, yfilt, z, corgram.colindex);
    RunningFactor(z,:) = [z (z-1)*runstep Phi0 tau1*1000 phi1 mintau1*1000 maxtau1*1000 2*width*1000 centlin width2(1) width2(2) width2(3) width2(4) width2(6) width2(7) width2(8) width2(9)];
    
    waitbar(z/length(corgram.taxis))
    
end

RunningFactor(z,:) = [z (z-1)*runstep Phi0 tau1*1000 phi1 mintau1*1000 maxtau1*1000 2*width*1000 centlin width2(1) width2(2) width2(3) width2(4) width2(6) width2(7) width2(8) width2(9)];

close(h)

%% Graphics

axes(handles.correlogram)
[~,H] = contourf(corgram.taxis, corgram.tauaxis(1:10:end)*1000, corgram.cor(1:10:end,:));
set(H,'LineStyle','none');
ax = gca;
axis([0 length(acf.y)/acf.fs 0 tmax*1000])
xlabel('Time [s]')
ylabel('Delay time [s]')
grid off

set(handles.radiobuttontau1, 'Value', 1.0);

cla(handles.acffactor)
axes(handles.acffactor)
plot(RunningFactor(:,2), RunningFactor(:,4),'k');
xlabel('Time [s]')
ylabel('\tau_1 [ms]')
axis([0 length(acf.y)/acf.fs 0 maxtau1*1000])

cla(handles.runningacf1)
axes(handles.runningacf1)
plot(acfplot(:,1)*1000, acfplot(:,2),'k', RunningFactor(z,4), RunningFactor(z,5), 'r.', [RunningFactor(z,4) RunningFactor(z,4)], [-1 1], 'r:', [0 tmax*1000], [RunningFactor(z,5) RunningFactor(z,5)], 'r:');
title(['Time: ', num2str(RunningFactor(z,2),4), ' s;  \tau_1: ', num2str(RunningFactor(z,4),3), ' ms;  \phi_1: ', num2str(RunningFactor(z,5),3)])
xlabel('Delay time [ms]')
ylabel('\phi(\tau)')
axis([0 tmax*1000 -1 1])
grid on

axes(handles.runningacf2)
cla(handles.runningacf2)
plot(acfplot(:,1)*1000, acfplot(:,2),'k', RunningFactor(z,8)/2, defwphi0, 'r.', [RunningFactor(z,8)/2 RunningFactor(z,8)/2], [-1 1], 'r:', [0, ceil(max(RunningFactor(:,6)))+1], [defwphi0 defwphi0], 'r:');
title(['W_\phi_(_0_): ', num2str(RunningFactor(z,8),3), ' ms'])
xlabel('Delay time [ms]')
ylabel('\phi(\tau)')
axis([0 ceil(max(RunningFactor(:,6)))+1 -1 1])

fileID = fopen('acf_iniparam.txt','w');
fprintf(fileID,'%g\t%g\t%g\t%g\t%g\t%g', [int runstep tmax maxtau1 mintau1 defwphi0]);
fclose(fileID);

handles.yfilt = yfilt;
handles.corgram = corgram;
handles.RunningFactor = RunningFactor;

guidata(hObject, handles);

set(handles.slider2, 'max', length(corgram.taxis), 'min', 1, 'SliderStep', [1/length(corgram.taxis) 10/length(corgram.taxis)], 'value', length(corgram.taxis));

% --------------------------------------------------------------------
function savefactors_Callback(~, ~, handles)

acf = handles.acf;
int =  handles.int;
tmax = handles.tmax;
runstep = handles.runstep;
RunningFactor = handles.RunningFactor;

exportXLS(acf, int, tmax, runstep, RunningFactor)

% --- Executes during object creation, after setting all properties.
function uipanel1_CreateFcn(~, ~, ~)

% --------------------------------------------------------------------
function uipanel1_SelectionChangeFcn(~, ~, handles)

acf = handles.acf;
maxtau1 = handles.maxtau1;
RunningFactor = handles.RunningFactor;
tmax = handles.maxtau1;

selection1 = get(handles.uipanel1,'SelectedObject');

switch get(selection1,'Tag')
    case 'radiobuttonphi0'
        axes(handles.acffactor)
        plot(RunningFactor(:,2), RunningFactor(:,3),'k');
        xlabel('Time [s]')
        ylabel('\Phi(0) [dB]')
        axis([0 length(acf.y)/acf.fs 10*floor(min(RunningFactor(:,3))/10)-5 10*ceil(max(RunningFactor(:,3))/10)+5])
    case 'radiobuttontau1'
        axes(handles.acffactor)
        plot(RunningFactor(:,2), RunningFactor(:,4),'k');
        xlabel('Time [s]')
        ylabel('\tau_1 [ms]')
        axis([0 length(acf.y)/acf.fs 0 maxtau1*1000])
    case 'radiobuttonphi1'
        axes(handles.acffactor)
        plot(RunningFactor(:,2), RunningFactor(:,5),'k');
        xlabel('Time [s]')
        ylabel('\phi_1')
        axis([0 length(acf.y)/acf.fs 0 1])
    case 'radiobuttonwphi0'
        axes(handles.acffactor)
        plot(RunningFactor(:,2), RunningFactor(:,8),'k');
        xlabel('Time [s]')
        ylabel('W_\phi_(_0_) [ms]')
        axis([0 length(acf.y)/acf.fs 0 ceil(max(RunningFactor(:,8)))])
    otherwise
        return
end

%% --- Executes on slider movement.
function slider2_Callback(hObject, ~, handles)

tmax = handles.tmax;
defwphi0 = handles.defwphi0;
corgram = handles.corgram;
RunningFactor = handles.RunningFactor;

set(handles.edit14, 'Enable', 'on')
set(handles.edit15, 'Enable', 'on')

z = floor(get(hObject,'value'));

acfplot = [corgram.tauaxis corgram.cor(:,z,:)];

axes(handles.runningacf1)
plot(acfplot(:,1)*1000, acfplot(:,2),'k', RunningFactor(z,4), RunningFactor(z,5), 'r.', [RunningFactor(z,4) RunningFactor(z,4)], [-1 1], 'r:', [0 tmax*1000], [RunningFactor(z,5) RunningFactor(z,5)], 'r:');
title(['Time: ', num2str(RunningFactor(z,2),4), ' s;  \tau_1: ', num2str(RunningFactor(z,4),3), ' ms;  \phi_1: ', num2str(RunningFactor(z,5),3)])
xlabel('Delay time [ms]')
ylabel('\phi(\tau)')
axis([0 tmax*1000 -1 1])
grid on

axes(handles.runningacf2)
plot(acfplot(:,1)*1000, acfplot(:,2),'k', RunningFactor(z,8)/2, defwphi0, 'r.', [RunningFactor(z,8)/2 RunningFactor(z,8)/2], [-1 1], 'r:', [0, ceil(max(RunningFactor(:,8)))+1], [defwphi0 defwphi0], 'r:');
title(['W_\phi_(_0_): ', num2str(RunningFactor(z,8),3), ' ms'])
xlabel('Delay time [ms]')
ylabel('\phi(\tau)')
axis([0 ceil(max(RunningFactor(:,8)))+1 -1 1])

set(handles.edit14,'string', RunningFactor(z,7)/1000);
set(handles.edit15,'string', RunningFactor(z,6)/1000);

handles.z = z;

guidata(hObject, handles);

% --- Executes during object creation, after setting all properties.
function slider2_CreateFcn(~, ~, ~)

function edit14_Callback(~, ~, ~)

% --- Executes during object creation, after setting all properties.
function edit14_CreateFcn(~, ~, ~)

function edit15_Callback(~, ~, ~)

% --- Executes during object creation, after setting all properties.
function edit15_CreateFcn(~, ~, ~)

% --- Executes on button press in Recalculate.
function Recalculate_Callback(hObject, ~, handles)

clear maxtau1 mintau1 handles.maxtau1 handles.mintau1

z = handles.z;
acf = handles.acf;
runstep = handles.runstep;
tmax = handles.tmax;
maxtau1 = str2double(get(handles.edit14,'string'));
mintau1 = str2double(get(handles.edit15,'string'));
defwphi0 = handles.defwphi0;
corgram = handles.corgram;

if mintau1 >= maxtau1
    warndlg(sprintf('Min. delay must be shorter than Max. delay'));
    return
end

cla(handles.runningacf1)

acfplot = [corgram.tauaxis corgram.cor(:,z,:)];
[tau1, phi1] = acffactor1(acf, tmax, maxtau1, mintau1, acfplot);

axes(handles.runningacf1)
plot(acfplot(:,1)*1000, acfplot(:,2),'k', tau1*1000, phi1, 'r.', [tau1*1000 tau1*1000], [-1 1], 'r:', [0 tmax*1000], [phi1 phi1], 'r:');
title(['Time: ', num2str((z-1)*runstep,4), ' s;  \tau_1: ', num2str(tau1*1000,3), ' ms;  \phi_1: ', num2str(phi1,3)])
xlabel('Delay time [ms]')
ylabel('\phi(\tau)')
axis([0 tmax*1000 -1 1])
grid on

set(handles.Revise, 'Enable', 'on');

handles.revisedRunningFactor = [tau1*1000 phi1 mintau1*1000 maxtau1*1000];

guidata(hObject, handles);

% --- Executes on button press in Revise.
function Revise_Callback(hObject, ~, handles)

acf = handles.acf;
maxtau1 = str2double(get(handles.maximumtau1,'string'));
RunningFactor = handles.RunningFactor;
revisedRunningFactor = handles.revisedRunningFactor;
z = handles.z;

RunningFactor(z,4:7) = revisedRunningFactor;

set(handles.radiobuttontau1, 'Value', 1.0);

cla(handles.acffactor)
axes(handles.acffactor)
plot(RunningFactor(:,2), RunningFactor(:,4),'k');
xlabel('Time [s]')
ylabel('\tau_1 [ms]')
axis([0 length(acf.y)/acf.fs 0 maxtau1*1000])

helpdlg('The value was revised.', 'Data revised')

handles.RunningFactor = RunningFactor;

guidata(hObject, handles);

% --- Executes on button press in Original.
function Original_Callback(~, ~, handles)

acf = handles.acf;

soundsc(acf.y, acf.fs);

% --- Executes on button press in tau1.
function tau1_Callback(~, ~, handles)

acf = handles.acf;
runstep = handles.runstep;
corgram = handles.corgram;
RunningFactor = handles.RunningFactor;

pitch1 = zeros(size(acf.y)+1);
for z = 1:corgram.ncol
    t = 0:1/acf.fs:runstep; % seconds
    f = 1000/RunningFactor(z,4); % Hz
    pitch1_2 = sin(2.*pi.*f.*t)';
    w = tukeywin(length(pitch1_2),0.01);
    pitch1_3 = pitch1_2.*w;
    for i = 1:floor(runstep*acf.fs)
        pitch1(i+corgram.colindex(z)-1) = pitch1(i+corgram.colindex(z)-1)+RunningFactor(z,5)*pitch1_3(i);
    end
end

soundsc(pitch1, acf.fs);

% --- Executes on button press in stop.
function stop_Callback(~, ~, ~)

clear sound

% --- Executes on button press in soundseg.
function soundseg_Callback(~, ~, handles)

acf = handles.acf;
int = handles.int;
corgram = handles.corgram;
z = handles.z;

soundsc(acf.y(corgram.colindex(z):corgram.colindex(z)+floor(int*acf.fs)), acf.fs);

% --- Executes on button press in tau1seg.
function tau1seg_Callback(~, ~, handles)

acf = handles.acf;
int = handles.int;
tmax = handles.tmax;
z = handles.z;
RunningFactor = handles.RunningFactor;

t = 0:1/acf.fs:int+tmax; % seconds
f = 1000/RunningFactor(z,4); % Hz
pitch1_2_seg = sin(2.*pi.*f.*t)';
w = tukeywin(length(pitch1_2_seg),0.01);
pitch1_3_seg = pitch1_2_seg.*w;

soundsc(pitch1_3_seg.*0.5, acf.fs);