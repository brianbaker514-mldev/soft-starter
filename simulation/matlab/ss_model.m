function r = ss_model(p)
%SS_MODEL  Motor, three antiparallel SCR pairs and supply, step by step in time.
%
%   r = ss_model(p)      p = settings from ss_params
%
% Result (one value per mains cycle):
%   r.t      time, s                 r.speed  speed / synchronous speed
%   r.irms   current of phase A, A   r.ipk    highest peak of the three currents, A
%   r.vrms   motor voltage A to star point, V RMS
%   r.te     mean torque, Nm         r.alpha  firing angle, degrees
% Waveforms in the window p.keep (one value per step):
%   r.w.t, r.w.vs (supply), r.w.vm (motor), r.w.i (currents), r.w.gate (1 = SCR gate on)
%
% Only basic MATLAB is used: no Simulink, no toolbox. It also runs in GNU Octave.
% Method: the stator currents are the state, the rotor flux is turned exactly in every step. A blocked SCR pair carries no current. An SCR without gate signal stops
% at the next current zero, as a real SCR does.

dt = p.dt;  n = round(p.tend / dt);  cyc = round(1 / p.hz / dt);
fixed = strcmp(p.mode, 'fixed');  direct = strcmp(p.mode, 'direct');
Ls = p.Lls + p.Lm;  Lr = p.Llr + p.Lm;  kr = p.Lm / Lr;  Tr = Lr / p.Rr;
if fixed
    R = p.R;  L = max(p.L, 20e-6);          % 20 uH keeps a purely resistive load solvable
else
    R = p.Rs + kr * p.Lm / Tr;  L = Ls - p.Lm * kr;
end
vp = p.vll * sqrt(2 / 3);  w0 = 2 * pi * p.hz;  ws = w0 / p.pp;
% plain variables instead of p.xxx make the loop faster
d120 = 2 * pi / 3;  s3 = 1 / sqrt(3);  h3 = sqrt(3) / 2;  pp = p.pp;  ramp = p.ramp;  scurve = p.scurve;
init = p.init;  span = p.init - p.final;  deg = 360 * p.hz;  square = p.square;
tload = p.load * p.Tn;  Tf = p.Tf;  dtJ = dt / p.J;  kt = 1.5 * pp * kr;
f1 = exp(-dt / Tr);  f2 = p.Lm / Tr * dt;  h = dt / L;  f = 1 / (1 + R * h);
al = 0;  g1 = 1;  g2 = 1;  g3 = 1;
if fixed, al = p.alpha; end

i1 = 0; i2 = 0; i3 = 0;                      % phase currents
fa = 0;  fb = 0;  wm = 0;  te = 0;                   % rotor flux, speed (rad/s), torque
q2 = 0; qv = 0; qt = 0; pk = 0; m = 0;
nc = floor(n / cyc);
r.t = zeros(1, nc); r.speed = r.t; r.irms = r.t; r.ipk = r.t; r.vrms = r.t; r.te = r.t; r.alpha = r.t;
k0 = max(1, round(p.keep(1) / dt) + 1);  k1 = min(n, round(p.keep(2) / dt));
nk = max(0, k1 - k0 + 1);
wt = zeros(1, nk); wv = zeros(3, nk); wm3 = zeros(3, nk); wi = zeros(3, nk); wg = zeros(3, nk);

for k = 1:n
    t = (k - 1) * dt;
    % --- firing angle and gates, same rules as control/core/ramp.c and gate_sched.c ---
    if ~direct
        if ~fixed
            x = t / ramp;
            if x > 1, x = 1; end
            if scurve, x = x * x * (3 - 2 * x); end
            al = init - span * x;
        end
        if al <= 30                          % the firmware keeps the gates on up to 30 degrees
            g1 = 1;  g2 = 1;  g3 = 1;
        else
            win = 65;                        % length of the gate signal, degrees
            if al < 40, win = 105 - al; end
            a = deg * t - al;
            g1 = a - 180 * floor(a / 180) < win;
            a = a - 120;
            g2 = a - 180 * floor(a / 180) < win;
            a = a - 120;
            g3 = a - 180 * floor(a / 180) < win;
        end
    end
    % --- supply and motor back-EMF ---
    v1 = vp * sin(w0 * t);  v2 = vp * sin(w0 * t - d120);  v3 = -v1 - v2;
    if fixed
        e1 = 0;  e2 = 0;  e3 = 0;
    else
        w = pp * wm;                         % rotor flux (fa, fb) in the stator frame
        e1 = kr * (-fa / Tr - w * fb);
        x = kr * (-fb / Tr + w * fa);
        e2 = -0.5 * e1 + h3 * x;  e3 = -e1 - e2;
        ib = (i2 - i3) * s3;
        te = kt * (fa * ib - fb * i1);
        c = cos(w * dt) * f1;  s = sin(w * dt) * f1;   % exact turn and decay in one step
        x = c * fa - s * fb + f2 * i1;
        fb = s * fa + c * fb + f2 * ib;
        fa = x;
        x = wm / ws;
        if square, x = x * x; else, x = 1; end
        x = te - tload * x - Tf;
        if wm > 0 || x > 0
            wm = wm + dtJ * x;
            if wm < 0, wm = 0; end
        end
    end
    % --- which SCR pairs conduct ---
    c1 = g1 || i1 ~= 0;  c2 = g2 || i2 ~= 0;  c3 = g3 || i3 ~= 0;
    nn = c1 + c2 + c3;
    if nn == 0
        vn = (v1 + v2 + v3 - e1 - e2 - e3) / 3;
    else                                     % voltage of the motor star point
        vn = (c1 * (v1 - e1) + c2 * (v2 - e2) + c3 * (v3 - e3)) / nn;
    end
    u1 = vn + e1;  u2 = vn + e2;  u3 = vn + e3;   % terminals of blocked phases
    if nn < 2
        i1 = 0;  i2 = 0;  i3 = 0;
        if c1, u1 = v1; end
        if c2, u2 = v2; end
        if c3, u3 = v3; end
    else
        if c1, u1 = v1; d = (i1 + h * (v1 - vn - e1)) * f; if ~g1 && i1 * d <= 0, d = 0; end, i1 = d; else, i1 = 0; end
        if c2, u2 = v2; d = (i2 + h * (v2 - vn - e2)) * f; if ~g2 && i2 * d <= 0, d = 0; end, i2 = d; else, i2 = 0; end
        if c3, u3 = v3; d = (i3 + h * (v3 - vn - e3)) * f; if ~g3 && i3 * d <= 0, d = 0; end, i3 = d; else, i3 = 0; end
        on = (i1 ~= 0) + (i2 ~= 0) + (i3 ~= 0);
        if on < 2
            i1 = 0;  i2 = 0;  i3 = 0;
        else                                 % star without neutral: the sum stays zero
            s = (i1 + i2 + i3) / on;
            if i1 ~= 0, i1 = i1 - s; end
            if i2 ~= 0, i2 = i2 - s; end
            if i3 ~= 0, i3 = i3 - s; end
        end
    end
    % --- results ---
    q2 = q2 + i1 * i1;  qv = qv + (u1 - vn)^2;  qt = qt + te;
    if abs(i1) > pk, pk = abs(i1); end
    if abs(i2) > pk, pk = abs(i2); end
    if abs(i3) > pk, pk = abs(i3); end
    if mod(k, cyc) == 0
        m = m + 1;
        r.t(m) = t;  r.speed(m) = wm / ws;  r.irms(m) = sqrt(q2 / cyc);  r.ipk(m) = pk;
        r.vrms(m) = sqrt(qv / cyc);  r.te(m) = qt / cyc;  r.alpha(m) = al;
        q2 = 0;  qv = 0;  qt = 0;  pk = 0;
    end
    if k >= k0 && k <= k1
        j = k - k0 + 1;
        wt(j) = t;  wv(:, j) = [v1; v2; v3];  wm3(:, j) = [u1; u2; u3] - vn;
        wi(:, j) = [i1; i2; i3];  wg(:, j) = [g1; g2; g3];
    end
end
r.w.t = wt;  r.w.vs = wv;  r.w.vm = wm3;  r.w.i = wi;  r.w.gate = wg;
end
