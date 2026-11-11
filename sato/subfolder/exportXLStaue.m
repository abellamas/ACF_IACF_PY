function exportXLStaue(acf, int, RunningFactor)

filename = strrep(acf.file,'.wav',['_',num2str(int),'_taue.xls']);
fid = fopen(filename,'w');

fprintf(fid,'Time[s]\ttaue[ms]\tR\tDelta\ttau_max[ms]\tintACF\n');

for i = 1:size(RunningFactor)
    fprintf(fid,'%f\t%f\t%f\t%f\t%f\t%f\n', RunningFactor(i,:));
end

fclose(fid);

helpdlg('ACF parameters have been saved.', 'Data saved')