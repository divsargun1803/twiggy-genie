import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
restaurants=json.loads((ROOT/'data/restaurants.json').read_text())
dishes=json.loads((ROOT/'data/dishes.json').read_text())
by_id={r['id']:r for r in restaurants}
checks=[('Paneer Biryani','Pune'),('Chicken Biryani','Delhi'),('Chicken Biryani','Bengaluru'),('Prawn Curry','Chennai')]
for name,city in checks:
    matches=[d for d in dishes if name.lower() in d['name'].lower() and by_id[d['restaurant_id']]['city']==city]
    print(f'{name} in {city}: {len(matches)} matching dishes')
for exact in ['Spice House 7']:
    print(f'Restaurant {exact!r}:',sum(r['name'].lower()==exact.lower() for r in restaurants),'exact matches')
