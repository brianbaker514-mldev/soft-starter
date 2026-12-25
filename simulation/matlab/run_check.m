% RUN_CHECK  Checks the model against the reference simulation of this project.
% The reference is docs/thesis/sim.c: it runs the real firmware source files with a step of
% 1 us. Run this after a change in ss_model.m. Settings in ss_params.m must be unchanged.

ok = true;
%        angle  R     L        current A  voltage V   (reference)
ref = [  40     1     0        219.2      219.3
         60     1     0        193.9      194.2
         90     1     0        124.6      125.1
        120     1     0         47.7       48.1
         40     0.17  1.48e-3  466.5      230.9
         75     0.17  1.48e-3  424.4      220.2
         90     0.17  1.48e-3  292.8      181.4
        105     0.17  1.48e-3  158.3      130.9
        120     0.17  1.48e-3   41.9       62.7];
p = ss_params();  p.mode = 'fixed';  p.tend = 0.6;  p.dt = 20e-6;
for k = 1:size(ref, 1)
    p.alpha = ref(k, 1);  p.R = ref(k, 2);  p.L = ref(k, 3);
    r = ss_model(p);
    d = [r.irms(end) - ref(k, 4), r.vrms(end) - ref(k, 5)];
    good = abs(d(1)) < 0.03 * ref(k, 4) + 0.5 && abs(d(2)) < 0.03 * ref(k, 5) + 0.5;
    ok = ok && good;
    fprintf('angle %3d, R %.2f: %6.1f A (reference %6.1f), %6.1f V (%6.1f)  %s\n', p.alpha, p.R, ...
            r.irms(end), ref(k, 4), r.vrms(end), ref(k, 5), char('FAIL' * ~good + 'ok  ' * good));
end
%         peak A   RMS A   time to 95 % speed
names = {'direct', 'soft'};  ref = [897.8 551.6 0.80; 404.7 297.6 4.27];  tend = [2 5];
for k = 1:2
    p = ss_params();  p.mode = names{k};  p.tend = tend(k);
    r = ss_model(p);
    v = [max(r.ipk), max(r.irms), r.t(find(r.speed > 0.95, 1))];
    good = all(abs(v - ref(k, :)) < [0.03 0.03 0.03] .* ref(k, :) + [0 0 0.03]);
    ok = ok && good;
    fprintf('%-6s start: peak %.0f A (%.0f), RMS %.0f A (%.0f), %.2f s (%.2f)  %s\n', names{k}, v(1), ref(k, 1), ...
            v(2), ref(k, 2), v(3), ref(k, 3), char('FAIL' * ~good + 'ok  ' * good));
end
if ok, disp('All checks passed.'); else, error('The model does not agree with the reference.'); end
