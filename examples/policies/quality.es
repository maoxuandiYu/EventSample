archive facilities_quality
grid 5m
scope day partial
quality rmse <= 2
keep peak     when value > 1000 via auto
keep quarter  when mean(15m) > 1000 via auto
keep hourly   when mean(60m) > 1000 via auto
minimize bytes
end
