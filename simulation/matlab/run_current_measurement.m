% RUN_CURRENT_MEASUREMENT  How exact is the displayed current?
% Compares the present burden (1 kOhm with 10 uF) and the proposed one (470 Ohm with 10 nF).
% The chain is the same as on the board and in measure/core/rms.c:
%   motor current -> transformer 120 A per mA -> rectifier -> burden R parallel C -> ADC, 4 kHz
%   -> correction x = mean of two samples + tau * slope -> RMS

p = ss_params();
p.mode = 'fixed';  p.R = 0.17;  p.L = 1.48e-3;  p.tend = 0.8;  p.keep = [0.3 0.7];
fs = 4000;                             % samples per second in the firmware
angles = [70 90 105 115];
%        R, Ohm    C, F      time constant that the program uses, s
cases = [1000      10e-6     10e-3
         1000      12e-6     10e-3     % capacitor +20 %, a normal tolerance
         1000       8e-6     10e-3     % capacitor -20 %
          470      10e-9     0         % proposed circuit
          470      12e-9     0];
names = {'1k 10uF', '1k 12uF', '1k 8uF', '470R 10nF', '470R 12nF'};

fprintf('\nError of the displayed current in percent\nangle  true A ');
fprintf('%11s', names{:});  fprintf('\n');
err = zeros(numel(angles), size(cases, 1));
for a = 1:numel(angles)
    p.alpha = angles(a);
    r = ss_model(p);
    i = abs(r.w.i(1, :));  t = r.w.t;
    late = t >= 0.5;                   % the first 0.2 s let the capacitor settle
    true_rms = sqrt(mean(i(late) .^ 2));
    fprintf('%4d %8.1f ', angles(a), true_rms);
    for c = 1:size(cases, 1)
        R = cases(c, 1);  tau = R * cases(c, 2);  T = cases(c, 3);
        g = exp(-p.dt / tau);          % exact step of the RC element
        u = filter((1 - g) * R * 1e-3 / 120, [1 -g], i);          % V at the ADC
        ts = 0.5:1 / fs:0.7 - 1 / fs;
        n = min(floor(interp1(t, u, ts) / 3.3 * 4096), 4095);     % ADC counts
        x = 0.5 * (n(2:end) + n(1:end-1)) + T * fs * diff(n);     % firmware correction
        shown = sqrt(mean(x .^ 2)) * 3.3 / 4096 * 120 / (R * 1e-3);
        err(a, c) = 100 * (shown / true_rms - 1);
        fprintf('%10.1f%%', err(a, c));
    end
    fprintf('\n');
end
fprintf('\nAbove 396 A peak the present circuit is at the end of the ADC range (3.3 V), so 70 degrees reads too low.');
fprintf(['\nWith the present burden the result depends on the tolerance of the capacitor,\n' ...
         'with the proposed burden it does not. Do not mix them: 10 nF needs 470 Ohm and the\n' ...
         'filter constant 0 on the display.\n']);
figure('Name', 'Current measurement');
bar(angles, err); grid on; xlabel('firing angle, degrees'); ylabel('error, %'); legend(names{:});
