archive facilities
grid 5m
scope day partial
budget 144 bytes
keep peak     when value > 1000 via tag
keep quarter  when mean(15m) > 1000 via curve
keep hourly   when mean(60m) > 1000 via auto
minimize rmse
end
