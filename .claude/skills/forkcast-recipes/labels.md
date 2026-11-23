# Diet and allergy labels

The page's `labelProblems()` function (between the `LABEL-RULES` markers in `cook-tonight.html`) enforces these rules, and the finish-line gate runs it. Read this file to get the labels right the first time.

## `diet`: which diets the meal suits
| Meal contains | `diet` |
|---|---|
| no animal products at all | `VEGAN` (vegetarian, vegan, pescatarian) |
| dairy, eggs or honey, but no meat or fish | `VEGGIE` (vegetarian, pescatarian) |
| fish or seafood, but no meat | `FISHY` (pescatarian) |
| any meat (chicken, beef, pork, bacon, chorizo, sausage…) | `[]` |

Hidden animal products: honey isn't vegan; Parmesan uses animal rennet, so write "Parmesan or vegetarian hard cheese"; Thai curry pastes often contain shrimp paste.

## `contains`: the 8 tracked allergens
| Allergen | Look for |
|---|---|
| gluten | flour, bread, pita, bagel, pasta, noodles (not rice noodles), tortillas (not corn), oats, granola, couscous, dumplings, **soy sauce** |
| dairy | milk, butter, cream, cheese, yogurt, ghee (not coconut, oat or soy milk, and not peanut butter) |
| nuts | peanuts, almonds, cashews, walnuts, hazelnuts, pecans, pistachios, nut butters |
| eggs | eggs, mayonnaise, egg noodles |
| fish | salmon, tuna, cod, anchovies, sardines… |
| shellfish | shrimp, prawns, crab, mussels, squid… |
| soy | soy sauce, tofu, soy milk, miso, edamame |
| sesame | sesame oil and seeds, tahini, hummus |

**When unsure, list it.** A label that's too cautious only hides a meal; a missing one can make someone ill.

## Swaps
A swap suggestion (in a translation or a recipe) must not change the labels:
- It must fit every diet in `diet`. No honey, butter or eggs as a swap in a vegan meal.
- It must not bring an allergen that's missing from `contains`. No almond milk in a nut-free meal, no soy sauce in a gluten-free one.
- If no safe swap exists, give none.
