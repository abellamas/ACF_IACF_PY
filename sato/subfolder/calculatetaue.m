function [taue, corr, Delta] = calculatetaue(acf, acfplot)

for i = 1:floor(0.05*acf.fs)
    if acfplot(i,2) < 0
        tg = i; break,
    end
end

[~, i_tau] = max(acfplot(tg:end,2));
phi1 = acfplot(i_tau+tg-1,2);

if phi1 <= 0.1
    
    for i = 1:length(acfplot)
        if acfplot(i,2) < 0.1
            taue = acfplot(i,1);
            break
        end
    end
    Delta = 0; corr = 0;
    
else
    
    lgacfplot = [acfplot(:,1) 10*log10(abs(acfplot(:,2)))];
%     [taue_02, cor_02] = regpoints(fs, lgacfplot, 0.002, 5);
    [taue_03, cor_03, ~, ~] = regpoints(acf, lgacfplot, 0.003, 10);
    [taue_04, cor_04, ~, ~] = regpoints(acf, lgacfplot, 0.004, 10);
    [taue_05, cor_05, ~, ~] = regpoints(acf, lgacfplot, 0.005, 10);
    [taue_06, cor_06, ~, ~] = regpoints(acf, lgacfplot, 0.006, 10);
    [taue_07, cor_07, ~, ~] = regpoints(acf, lgacfplot, 0.007, 10);
    [taue_08, cor_08, ~, ~] = regpoints(acf, lgacfplot, 0.008, 10);
    [taue_09, cor_09, ~, ~] = regpoints(acf, lgacfplot, 0.009, 10);
    [taue_10, cor_10, ~, ~] = regpoints(acf, lgacfplot, 0.010, 10);
    
    set_taue = [taue_03 taue_04 taue_05 taue_06 taue_07 taue_08 taue_09 taue_10
        cor_03(1,2) cor_04(1,2) cor_05(1,2) cor_06(1,2) cor_07(1,2) cor_08(1,2) cor_09(1,2) cor_10(1,2)]';
    [corr, index_taue] = max(set_taue(:,2));
    taue = set_taue(index_taue,1);
    Delta = (index_taue+2)/1000;
    
    if corr < 0.85
        [taue_20, cor_20, ~] = regpoints(acf, lgacfplot, 0.020, 10); % calculation of taue (every 20 ms)
        if cor_20(1,2) > corr
            Delta = 0.02; corr = cor_20(1,2); taue = taue_20;
        end
    end
    
    if corr < 0.85
        [taue_30, cor_30, ~] = regpoints(acf, lgacfplot, 0.030, 6); % calculation of taue (every 30 ms)
        if cor_30(1,2) > corr
            Delta = 0.03; corr = cor_30(1,2); taue = taue_30;
        end
    end
    
    if corr < 0.85
        [taue_40, cor_40, ~] = regpoints(acf, lgacfplot, 0.040, 5); % calculation of taue (every 40 ms)
        if cor_40(1,2) > corr
            Delta = 0.04; corr = cor_40(1,2); taue = taue_40;
        end
    end
    
    if corr < 0.85
        [taue_50, cor_50, ~] = regpoints(acf, lgacfplot, 0.050, 4); % calculation of taue (every 50 ms)
        if cor_50(1,2) > corr
            Delta = 0.05; corr = cor_50(1,2); taue = taue_50;
        end
    end
    
    if taue < 0
        for i = 1:length(acfplot)
            if acfplot(i,2) < 0.1
                taue = acfplot(i,1); break
            end
        end
        Delta = 0; corr = 0;
    end
    
end