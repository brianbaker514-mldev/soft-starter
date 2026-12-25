% RUN_VOLTAGE_VS_ANGLE  Motor voltage and current at a fixed firing angle.
% Two loads: resistors (1 Ohm per phase) and a motor that stands still (0.17 Ohm + 1.48 mH).
% Use it to see why a motor needs larger angles than a resistor: below about 60 degrees the
% motor already gets full voltage, because its current lags the voltage.

angles = 30:10:140;
p = ss_params();  p.mode = 'fixed';  p.tend = 0.6;
loads = [1 0; 0.17 1.48e-3];                    % [R L] per phase
names = {'resistor', 'motor at standstill'};
V = zeros(2, numel(angles));  I = V;
for k = 1:2
    p.R = loads(k, 1);  p.L = loads(k, 2);
    for j = 1:numel(angles)
        p.alpha = angles(j);
        r = ss_model(p);
        V(k, j) = r.vrms(end);  I(k, j) = r.irms(end);
    end
end
fprintf('\nangle   %-20s %s\n', names{1}, names{2});
for j = 1:numel(angles)
    fprintf('%4d   %6.0f V %6.0f A    %6.0f V %6.0f A\n', angles(j), V(1, j), I(1, j), V(2, j), I(2, j));
end
figure('Name', 'Voltage over firing angle');
plot(angles, 100 * V' / (p.vll / sqrt(3)), '-o'); grid on
xlabel('firing angle, degrees'); ylabel('motor voltage, % of full voltage'); legend(names{:});
title('Three antiparallel SCR pairs, star without neutral');
