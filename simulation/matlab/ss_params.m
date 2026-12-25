function p = ss_params()
%SS_PARAMS  All settings of the soft starter simulation. Change values here.
%
% The motor values are ASSUMED (typical 40 kW, 4 poles). They are not measured on your
% motor. Replace them with the data of your motor before you trust any current value.

% --- supply ---
p.vll    = 400;      % line voltage, V RMS
p.hz     = 50;       % frequency, Hz

% --- motor, star equivalent, per phase (ASSUMED) ---
p.Rs     = 0.100;    % stator resistance, Ohm
p.Rr     = 0.070;    % rotor resistance, Ohm
p.Lls    = 0.75e-3;  % stator leakage inductance, H
p.Llr    = 0.75e-3;  % rotor leakage inductance, H
p.Lm     = 25e-3;    % magnetising inductance, H
p.pp     = 2;        % pole pairs (4 poles = 2)
p.Irated = 73.8;     % rated current, A

% --- mechanics (ASSUMED) ---
p.J      = 2.0;      % total inertia, kg m2
p.Tn     = 261;      % rated torque, Nm
p.Tf     = 6;        % friction torque, Nm
p.load   = 1.0;      % load torque / rated torque at full speed
p.square = 1;        % 1 = fan or pump (torque rises with speed squared), 0 = constant torque

% --- soft starter, same meaning as the parameters on the display ---
p.init   = 120;      % initial angle, degrees after the voltage zero
p.final  = 10;       % end angle, degrees
p.ramp   = 10;       % ramp time, s
p.scurve = 0;        % 0 = linear ramp, 1 = S-curve

% --- simulation ---
p.mode   = 'soft';   % 'soft' = soft start, 'direct' = direct on line, 'fixed' = fixed angle, R-L load
p.alpha  = 90;       % firing angle for mode 'fixed', degrees
p.R      = 1;        % load for mode 'fixed', Ohm per phase (star, neutral not connected)
p.L      = 0;        % load for mode 'fixed', H per phase
p.dt     = 50e-6;    % time step, s (1/dt must be a multiple of the frequency)
p.tend   = 12;       % simulated time, s
p.keep   = [0 0];    % time window [from to] in s, for which waveforms are stored
end
