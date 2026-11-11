function exportXLSiacf(iacf, int, RunningFactor)

filename = strrep(iacf.file,'.wav',['_',num2str(int),'_iacf.xls']);

fid = fopen(filename,'w');
fprintf(fid,'Time[s]\tIACC\ttauIACC[ms]\tWIACC[ms]\n');
for i = 1:size(RunningFactor)
    fprintf(fid,'%f\t%f\t%f\t%f\n', RunningFactor(i,:));
end
fclose(fid);

helpdlg('IACF parameters have been saved.', 'Data saved')