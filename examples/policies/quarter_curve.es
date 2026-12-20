archive campus_co2
grid 5m
scope day partial
budget 432 bytes shared
keep peak     when value > 1000 via auto
keep quarter  when mean(15m) > 1000 via curve
keep hourly   when mean(60m) > 1000 via auto
minimize rmse
end
