function exportXLS(acf, int, tmax, runstep, RunningFactor)

filename = strrep(acf.file,'.wav',['_',num2str(int*1000),'_',num2str(tmax*1000),'_',num2str(runstep*1000),'_acf.xls']);
fid = fopen(filename,'w');
fprintf(fid,'frame\ttime[s]\tPhi(0)[dB]\ttau1[ms]\tphi1\tMintau1[ms]\tMaxtau1[ms]\tWPhi(0)[ms]\tcentroid[Hz]\tW1[ms]\tW2[ms]\tW3[ms]\tW4[ms]\tW6[ms]\tW7[ms]\tW8[ms]\tW9[ms]\n');
for i = 1:size(RunningFactor)
    fprintf(fid,'%f\t%f\t%f\t%f\t%f\t%f\t%f\t%f\t%f\t%f\t%f\t%f\t%f\t%f\t%f\t%f\t%f\n', RunningFactor(i,:));
end
fclose(fid);
helpdlg('ACF parameters have been saved.', 'Data saved')