# Progress photos and measurements

- **How often:** measurements weekly, photos every 2-4 weeks. Shorter gaps are mostly noise.
- **When:** same time of day, before food.
- **Waist:** at the belly button, relaxed, after a normal breath out. `bin/macros.py measure waist <n>`
- **Photos:** front, side, back. Same spot, light, distance and clothes. Save as `data/photos/YYYY-MM-DD-front.jpg`.
- Your agent doesn't need to see them. Showing it a photo sends the photo to its provider.
- Reminder: `bin/remind.py add "Progress photos" "Same spot and light as last time" morning Sun every-weeks 4`,
  or weekly: `bin/remind.py add "Waist" "Before food, relaxed" morning Sun`
