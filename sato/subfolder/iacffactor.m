function [IACC, tauiacc, wiacc, wpls, wmns] = iacffactor(iacf, ccfplot, maxintdelay)

%IACC
tau_center = ceil(length(ccfplot)/2);
t1_lim = ceil(tau_center-maxintdelay/1000*iacf.fs);
t2_lim = floor(tau_center+maxintdelay/1000*iacf.fs);
range_iacf = ccfplot(t1_lim:t2_lim, :);
[IACC, index] = max(range_iacf(:,2));

%tau_IACC
tauiacc  = ccfplot(t1_lim+index-1, 1);

%W_IACC
dlt = 0.1;
mns0 = ccfplot(1:t1_lim+index-1, :);
mns = flipdim(mns0, 1);

for i = 1:length(mns)
    if mns(i,2) < (1-dlt)*IACC
        mns2 = mns(i,1)+2/iacf.fs;
        break
    end
end

pls = ccfplot(t1_lim+index-1:end,:);

for i = 1:length(pls)
    if pls(i,2) < (1-dlt)*IACC
        pls2 = pls(i,1)-2/iacf.fs;
        break
    end
end

wiacc = abs(pls2-mns2);