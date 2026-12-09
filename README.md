# Recipe Box

Family recipes, as a website and a home-screen app.

**Site:** https://curtisosborn.github.io/Recipe-Box/

`main` is what GitHub Pages publishes. On an iPhone, open the link in Safari, tap Share, then **Add to Home Screen**. It opens full screen, and after the first visit it still opens offline. Leave the home-screen icon in place. The next time you open it online, it picks up new recipes.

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

You can also add and edit from the app. Open the gear and paste a GitHub fine-grained personal access token. It stays in this browser only and is never committed.

1. Open [github.com/settings/personal-access-tokens/new](https://github.com/settings/personal-access-tokens/new).
2. Repository access: **Only select repositories**, then choose **Recipe-Box**.
3. Permissions: **Contents: Read and write** and **Actions: Read and write**.
4. Generate the token and paste it in Settings.

With a token, Add, Edit, and Delete commit to `main`. The site shows the change in about a minute. Without a token, those changes stay on that phone.

**Add from link** takes a recipe URL. The app starts `.github/workflows/import-recipe.yml`, which fetches the page, reads schema.org Recipe data, and commits a new file. If that page has no readable recipe, paste the text instead and the form fills in what it can.

## What the files are

- `index.html` is the app
- `recipes/*.json` is one recipe each
- `recipes/index.json` is the list of ids to load
- `scripts/import_recipe.py` turns a recipe page into that JSON
- `manifest.json`, `sw.js`, and `icons/` make the home-screen icon and the offline copy
