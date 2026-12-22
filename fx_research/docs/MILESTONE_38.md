# Milestone 38 · Forecast coverage

Expand **Forecast coverage** in the [command centre](http://127.0.0.1:8765/). The initial list shows pairs with incomplete original coverage or timestamp issues. **Show all pairs** includes the full universe. Select any 6, 12 or 30 bar window to open that pair and horizon. This clears watchlist filters and preserves pins.

Original windows come from the current forecast batch, including previews. Recovered windows come from the separate calendar replay and remain excluded from rankings and prospective results. Unavailable means neither source supplied that window. The dashboard suppresses the replay and calendar details when the batch cutoff or issuance differs.

The worker compares archived timestamps with the last 21 scheduled H4 closes through the cutoff. The panel lists missing expected times, extra times outside the schedule and repeated timestamps in UTC. An absent archive is reported separately. Timestamps alone cannot establish model eligibility or price quality.

At the December 22, 2026 08:00 UTC cutoff, AUDCAD, AUDUSD, CADCHF, GBPAUD, GBPCAD and USDCAD each included an extra December 19 00:00 UTC candle. The resulting Saturday to Monday interval was 52 hours. The frozen input check allows four hours or a 56-hour weekend interval ending Monday at 04:00 UTC. All 18 affected windows were available through the separate calendar replay. The original study and archived candles remain unchanged.
