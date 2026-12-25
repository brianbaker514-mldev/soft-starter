% RUN_MOTOR_START  Soft start compared with a direct start.
% Change the settings in ss_params.m, or below after "p = ss_params()".
% Run time: a few seconds in MATLAB, about one minute in Octave.

p = ss_params();
p.keep = [2 2.04];                     % waveforms of two mains cycles, 2 s after the start
soft = ss_model(p);
q = p;  q.mode = 'direct';  q.tend = 4;
dol = ss_model(q);

up = @(r) r.t(min([find(r.speed > 0.95, 1), numel(r.t)]));
fprintf('\n                          direct     soft\n');
fprintf('Highest peak current   %8.0f %8.0f  A\n', max(dol.ipk), max(soft.ipk));
fprintf('Highest RMS current    %8.0f %8.0f  A\n', max(dol.irms), max(soft.irms));
fprintf('  times rated current  %8.1f %8.1f\n', max(dol.irms) / p.Irated, max(soft.irms) / p.Irated);
fprintf('Time to 95 %% speed     %8.1f %8.1f  s\n', up(dol), up(soft));
fprintf('Speed at the end       %8.1f %8.1f  %%\n', 100 * dol.speed(end), 100 * soft.speed(end));
if soft.speed(end) < 0.95
    fprintf('WARNING: the motor does not reach full speed in this time.\n');
end

figure('Name', 'Motor start');
subplot(3, 1, 1); plot(soft.t, soft.irms, dol.t, dol.irms); grid on
ylabel('current, A RMS'); legend('soft start', 'direct'); title('Motor start (assumed motor data)');
subplot(3, 1, 2); plot(soft.t, 100 * soft.speed, dol.t, 100 * dol.speed); grid on; ylabel('speed, %');
subplot(3, 1, 3); plot(soft.t, soft.alpha, soft.t, soft.vrms); grid on
xlabel('time, s'); legend('firing angle, degrees', 'motor voltage, V RMS');

figure('Name', 'Waveforms');
ms = 1000 * (soft.w.t - soft.w.t(1));
subplot(3, 1, 1); plot(ms, soft.w.vs(1, :), ms, soft.w.vm(1, :)); grid on
ylabel('V'); legend('supply A', 'motor A'); title('Two mains cycles, 2 s after the start');
subplot(3, 1, 2); plot(ms, soft.w.i); grid on; ylabel('A'); legend('A', 'B', 'C');
subplot(3, 1, 3); plot(ms, soft.w.gate + [4; 2; 0] * ones(1, numel(ms))); ylim([-0.5 5.5]);
ylabel('gates A, B, C'); xlabel('time, ms');
