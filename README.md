# Recipe Box

Family recipes, as a website and a home-screen app.

**Site:** https://curtisosborn.github.io/Recipe-Box/

GitHub Pages still needs one switch: open Settings → Pages, choose **Deploy from a branch**, then **main** and **/ (root)**, and save. The link starts working a minute or two later.

On an iPhone, open that link in Safari, tap Share, then **Add to Home Screen**. It opens full screen, and after the first visit it still opens offline. The next time you open it online, new recipes show up on their own. Leave the home-screen icon in place.

## Add a recipe

The app loads one JSON file per recipe, plus the list in `recipes/index.json`.

1. Copy a file in `recipes/` to a new name, such as `recipes/sloppy-joes.json`. The filename without `.json` is the id. Use lowercase letters, numbers, and hyphens.
2. Fill in the same fields as the other files:
   - `title`, `servings`, and `tags` (a few short lowercase words)
   - `ingredients`: one object per ingredient. `qty` is a decimal (`0.75`, not `3/4`). `unit` is `cup`, `tbsp`, `tsp`, `lb`, `oz`, or `""` for a counted item like an onion. `grams` is a number, or `null` for a pinch or a dash.
   - `steps`: one string per step, with no numbers. Write times as `20 minutes` when you want a timer button.
   - `notes`, `source`, `created`, and `updated`. The last two are milliseconds since 1970 and can be the same number.
3. Add the id to the `recipes` array in `recipes/index.json`.
4. Optionally add a section to `All Recipes.md`. That file is only for reading. The app does not load it.
5. Commit and push to `main`.

```json
{ "grams": 680, "item": "ground beef", "qty": 1.5, "unit": "lb" }
```

Gram weights are what the Grams switch shows. The recipes already here use about 240 g per cup of water, 125 g per cup of all-purpose flour, and 6 g per teaspoon of salt.

A recipe you add, edit, or delete in the app stays on that phone. It is not written back to this repo. Deleting a recipe that has a file here only hides it on that phone.

## What the files are

- `index.html` is the app
- `recipes/*.json` is one recipe each
- `recipes/index.json` is the list of ids to load
- `manifest.json`, `sw.js`, and `icons/` make the home-screen icon and the offline copy
