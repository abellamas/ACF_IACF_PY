function [taue, cor, rr, reg0] = regpoints(acf, lgacfplot, Delta, forend)

p_taue = zeros(forend, 2);
for i = 2:forend
    r_taue = lgacfplot(floor((i-1)*Delta*acf.fs)+1:floor(i*Delta*acf.fs),[1 2]);
    [p_taue(i,2), ii] = max(r_taue(:,2));
    p_taue(i,1) = r_taue(ii,1);
end

index_taue = find(p_taue(:,2));
rr = p_taue(index_taue,:);
reg0 = polyfit(rr(:,1),rr(:,2),1);
taue = 1000*(-10-reg0(1,2))/reg0(1,1);
cor = -corrcoef(rr(:,1),rr(:,2));

if size(cor,1) == 1
    cor(1,2) = 0.0;
end