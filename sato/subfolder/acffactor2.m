function [width, width2] = acffactor2(acf, tmax, defwphi0, acfplot)

for i = 1:floor(tmax*acf.fs)
    if acfplot(i,2) < defwphi0
        tg2 = i;break,
    end
end
pls = acfplot(tg2-1:tg2,:);
width = interp1(pls(:,2),pls(:,1), defwphi0,'PCHIP');

%%%%% for research purpose
defwphi0 = [0.1:0.1:0.9];
Runningwphi0 = zeros(length(defwphi0),1);
for i = 1:length(defwphi0)
    
    for j = 1:floor(tmax*acf.fs)
        if acfplot(j,2) < defwphi0(i)
            tg3 = j;break,
        end
    end
    pls2 = acfplot(tg3-1:tg3,:);
    width2 = 2*interp1(pls2(:,2),pls2(:,1), defwphi0(i),'PCHIP')*1000;
        Runningwphi0(i,:) = [width2];
end
    Runningwphi0(i,:) = [width2];
    width2 = Runningwphi0';