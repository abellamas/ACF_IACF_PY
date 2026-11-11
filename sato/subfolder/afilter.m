function y = afilter(acf)
%    AFILTER  Design of a A-weighting filter.
%    y = afilter(x,fs) designs a digital A-weighting filter for
%    sampling frequency fs.
%    Warning: fs should normally be higher than 20 kHz. For example,
%    fs = 48000 yields a class 1-compliant filter.
%
%    Requires the Signal Processing Toolbox.


% Definition of analog A-weighting filter according to IEC/CD 1672.

[B,A] = adsgn(acf);
y = filter(B, A, acf.y);