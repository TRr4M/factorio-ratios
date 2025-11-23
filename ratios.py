import math
import json

DEBUG = False

def print_debug(s: str):
    if DEBUG:
        print(s)

type item_count = dict[str, float | int]

recipe_modules: dict[str, str] = {
    "Advanced Carbonic Asteroid Crushing": "Speed",
    "Advanced Metallic Asteroid Crushing": "Speed",
    "Advanced Oxide Asteroid Crushing": "Speed",
    "Carbonic Asteroid Crushing": "Speed",
    "Metallic Asteroid Crushing": "Speed",
    "Oxide Asteroid Crushing": "Speed",
    "Explosives": "Speed",
    "Piercing Rounds Magazine": "Speed"
}

ingredient_value: dict[str, float] = {
    "Metallic Asteroid Chunk": 1,
    "Oxide Asteroid Chunk": 1,
    "Carbonic Asteroid Chunk": 1
}
preferred_recipes: dict[str, list["Recipe"]] = {}
"""Maps ingredients to their preferred recipe in descending order"""

def calculate_cost(ingredient: str) -> float:
    if ingredient_value.get(ingredient) is not None:
        return ingredient_value[ingredient]
    if not preferred_recipes.get(ingredient):
        ingredient_value[ingredient] = 1
        return 1 # Guess
    efficiency = max([recipe.get_efficiency(ingredient) for recipe in preferred_recipes[ingredient]])
    cost = 1 / efficiency
    ingredient_value[ingredient] = cost
    return cost

class Machine:
    def __init__(self, name: str, base_speed: float, base_productivity: float, module_slots: int, power_consumption: float):
        self.name = name
        self.base_speed = base_speed
        self.base_productivity = base_productivity
        self.module_slots = module_slots
        self.power_consumption = power_consumption
    def __repr__(self):
        return self.name

class Recipe:
    def __init__(self, name: str, inputs: item_count, outputs: item_count, duration: float, machine: Machine):
        self.name = name
        self.inputs = inputs
        self.outputs = outputs
        self.duration = duration
        self.machine = machine
        self.cost: float | None = None
        self.flow: dict[str, float] | None = None
        self.modules: str | None = None
    def get_cost(self) -> float:
        cost = 0
        for k, v in self.inputs.items():
            cost += v * calculate_cost(k)
        return cost
    def get_efficiency(self, output: str) -> float:
        num_produced = self.outputs.get(output)
        if num_produced is None:
            return 0
        if self.cost is None:
            self.cost = self.get_cost()
        module_productivity = 1
        if self.modules == "Productivity":
            module_productivity += self.machine.module_slots * 0.06
        return num_produced * self.machine.base_productivity * module_productivity / self.cost
    def inputs_per_second(self) -> dict[str, float]:
        return {k: v * self.machine.base_speed / self.duration for k, v in self.inputs.items()}
    def outputs_per_second(self) -> dict[str, float]:
        module_productivity = 1
        module_speed = 1
        if self.modules == "Productivity":
            module_productivity += self.machine.module_slots * 0.06
            module_speed -= self.machine.module_slots * 0.1
        if self.modules == "Speed":
            module_speed += self.machine.module_slots * 0.5
        return {k: v * self.machine.base_speed * self.machine.base_productivity * module_productivity * module_speed / self.duration for k, v in self.outputs.items()}
    def __repr__(self):
        return self.name
    def get_flow(self) -> dict[str, float]:
        if self.flow is not None:
            return self.flow
        flow_per_second = self.outputs_per_second()
        for k, v in self.inputs_per_second().items():
            if flow_per_second.get(k) is None:
                flow_per_second[k] = 0
            flow_per_second[k] -= v
        self.flow = flow_per_second
        return self.flow

machines_list = [
    Machine("Electric Furnace", 2, 1, 2, 0.186),
    Machine("Foundry", 4, 1.5, 4, 2.58),
    Machine("Assembling Machine 3", 1.25, 1, 4, 0.388),
    Machine("Chemical Plant", 1, 1, 3, 0.217),
    Machine("Electromagnetic Plant", 2, 1.5, 5, 2.07),
    Machine("Crusher", 1, 1, 2, 0.558)
]
machines = {i.name: i for i in machines_list}

target: list[tuple[str, int]] = [
    ("Explosive Rocket", 2),
    ("Piercing Rounds Magazine", 4),
    ("Thruster Fuel", 600),
    ("Thruster Oxidizer", 600),
]

forbidden_recipes: set[str] = set()

# Load recipes
raw_ingredients: set[str] = set()
recipes: list[Recipe] = []
with open("recipes.json", "r") as file:
    raw_list: list = json.load(file)
    for raw_recipe in raw_list:
        if raw_recipe["name"] in forbidden_recipes:
            continue

        recipe = Recipe(
            raw_recipe["name"],
            raw_recipe["inputs"],
            raw_recipe["outputs"],
            raw_recipe["duration"],
            machines[raw_recipe["machine"]]
        )
        recipe.modules = recipe_modules.get(recipe.name)
        recipes.append(recipe)

        for i in recipe.outputs.keys():
            if i in raw_ingredients:
                raw_ingredients.remove(i)
            if preferred_recipes.get(i) is None:
                preferred_recipes[i] = []
            preferred_recipes[i].append(recipe)

        for i in recipe.inputs.keys():
            if i in preferred_recipes.keys():
                continue
            raw_ingredients.add(i)

raw_ingredients.add("Metallic Asteroid Chunk")
raw_ingredients.add("Oxide Asteroid Chunk")
raw_ingredients.add("Carbonic Asteroid Chunk")

# Determine preferred recipes
for ingredient, _recipes in preferred_recipes.items():
    def key(recipe: Recipe) -> float:
        return recipe.get_efficiency(ingredient)
    _recipes.sort(key=key, reverse=True)

# Balance
balance: dict[str, float] = {i[0]: -i[1] for i in target}
unbalanced_ingredients = {k for k, v in balance.items() if v}
recipes_used: dict[Recipe, int] = {i: 0 for i in recipes}
while unbalanced_ingredients:
    ingredient: str = None # type: ignore
    for i in unbalanced_ingredients:
        ingredient = i
        break
    print_debug(f"Picked ingredient {ingredient}")

    recipe = preferred_recipes[ingredient][0]
    delta = balance[ingredient]
    print_debug(f"Needs {-delta} more\nRecipe: {recipe}")

    # Find flow of recipe
    flow_per_second = recipe.get_flow().copy()
    print_debug(f"Flow of recipe: {flow_per_second}")

    # Scale recipe to satisfy demand
    scale = math.ceil(-delta / flow_per_second[ingredient])
    print_debug(f"Picked scale of {scale}")
    for k in flow_per_second.keys():
        flow_per_second[k] *= scale

    recipes_used[recipe] += scale
    for k, v in flow_per_second.items():
        if balance.get(k) is None:
            balance[k] = 0
        balance[k] += flow_per_second[k]
        if balance[k] >= 0 and k in unbalanced_ingredients:
            unbalanced_ingredients.remove(k)
        elif balance[k] < 0 and k not in raw_ingredients:
            unbalanced_ingredients.add(k)
    print_debug("")

unused: set[Recipe] = set()
for k, v in recipes_used.items():
    if v == 0:
        unused.add(k)
for k in unused:
    del recipes_used[k]

# Optimise
for recipe in recipes:
    if recipes_used.get(recipe) is None:
        continue

    flow_per_second = recipe.get_flow().copy()
    scale = math.floor(min([balance[k] / v for k, v in flow_per_second.items() if k not in raw_ingredients]))

    if scale <= 0:
        continue
    print_debug(f"Removing {scale}x {recipe}")

    for k in flow_per_second.keys():
        flow_per_second[k] *= scale

    recipes_used[recipe] -= scale
    for k, v in flow_per_second.items():
        if balance.get(k) is None:
            balance[k] = 0
        balance[k] -= flow_per_second[k]
print_debug("")

unused: set[Recipe] = set()
for k, v in recipes_used.items():
    if v == 0:
        unused.add(k)
for k in unused:
    del recipes_used[k]

# Print results
print("Raw ingredients required:")
for k, v in balance.items():
    if v < 0:
        print(f"  - {-round(v, 5)} {k} / second")
print()

print("Recipes needed:")
order = [k for k in recipes_used.keys()]
order.sort(key=lambda recipe: recipes_used[recipe], reverse=True)
for k in order:
    print(f"  - {recipes_used[k]} x {k} ({k.machine})")
print()

print("Machines needed:")
machines_needed: dict[Machine, int] = {}
for k, v in recipes_used.items():
    if machines_needed.get(k.machine) is None:
        machines_needed[k.machine] = 0
    machines_needed[k.machine] += v
order = [k for k in machines_needed.keys()]
order.sort(key=lambda m: machines_needed[m], reverse=True)
for k in order:
    print(f"  - {machines_needed[k]} x {k}")
print()

power_scale = 0
power_units = ["kW", "MW", "GW", "TW"]
power = 0
for k, v in recipes_used.items():
    module_power = 1
    if k.modules == "Speed":
        module_power += k.machine.module_slots * 0.7
    if k.modules == "Productivity":
        module_power += k.machine.module_slots * 0.6
    if k.modules == "Efficiency":
        module_power -= k.machine.module_slots * 0.65
    if module_power < 0.2:
        module_power = 0.2
    power += v * k.machine.power_consumption * module_power
power *= 1000
while power >= 1000:
    power /= 1000
    power_scale += 1
print(f"Max power draw: {round(power, 2)}{power_units[power_scale]}")
