archive gd_spread_cents
grid 60m
scope day partial
budget 48 bytes
keep negative  when value < 0 via auto
keep sustained when mean(240m) < 0 via auto
minimize rmse
end
