"use client";
import { useState } from "react";
import { RESTRICTIONS, SCOPES } from "@/lib/study-contract.mjs";
type Data = Record<string, any>;

function IngredientField({
  label,
  values,
  onChange,
  ingredients,
  id,
}: {
  label: string;
  values: string[];
  onChange: (v: string[]) => void;
  ingredients: string[];
  id: string;
}) {
  const [draft, setDraft] = useState("");
  function add() {
    const names = draft
      .split(/[,\n]/)
      .map((s) => s.trim())
      .filter(Boolean);
    onChange([...new Set([...values, ...names])].slice(0, 200));
    setDraft("");
  }
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <div className="row">
        <input
          id={id}
          className="input grow"
          list={id + "-options"}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              add();
            }
          }}
          placeholder="Find an ingredient…"
          maxLength={500}
        />
        <button
          type="button"
          className="button secondary"
          onClick={add}
          disabled={!draft.trim()}
        >
          Add
        </button>
      </div>
      <datalist id={id + "-options"}>
        {ingredients.map((name) => (
          <option value={name} key={name} />
        ))}
      </datalist>
      <div className="taglist">
        {values.map((name) => (
          <button
            type="button"
            key={name}
            className="chip"
            onClick={() => onChange(values.filter((n) => n !== name))}
            aria-label={`Remove ${name}`}
          >
            {name}
            <span aria-hidden="true"> ×</span>
          </button>
        ))}
      </div>
    </div>
  );
}

export function Preferences({
  value,
  onChange,
  ingredients,
  catalog,
}: {
  value: Data;
  onChange: (v: Data) => void;
  ingredients: string[];
  catalog?: string;
}) {
  const update = (key: string, v: any) => onChange({ ...value, [key]: v });
  return (
    <aside className="panel preferences stack">
      <div>
        <p className="eyebrow">Your kitchen</p>
        <h2>Preferences</h2>
        <p className="small muted">
          These apply equally to both lists and stay selected between searches.
        </p>
      </div>
      <label className="field">
        Look for
        <select
          className="input"
          value={value.recipe_scope}
          onChange={(e) => update("recipe_scope", e.target.value)}
        >
          {SCOPES.map((s) => (
            <option key={s} value={s}>
              {s === "all"
                ? "All recipe types"
                : s === "meals"
                  ? "Meals only"
                  : s[0].toUpperCase() + s.slice(1)}
            </option>
          ))}
        </select>
      </label>
      <fieldset>
        <legend>Additional food budget · TWD</legend>
        <label className="checkbox-line">
          <input
            type="checkbox"
            checked={value.budget === null}
            onChange={(e) => update("budget", e.target.checked ? null : 0)}
          />
          No limit
        </label>
        {value.budget !== null && (
          <label className="field">
            Maximum additional spend
            <input
              className="input"
              type="number"
              min={0}
              max={99999999.99}
              step="0.01"
              inputMode="decimal"
              value={value.budget}
              onChange={(e) =>
                update(
                  "budget",
                  e.target.value === "" ? 0 : Number(e.target.value),
                )
              }
            />
          </label>
        )}
      </fieldset>
      <IngredientField
        id="pantry"
        label="Ingredients I already have"
        values={value.available_ingredients}
        onChange={(v) => update("available_ingredients", v)}
        ingredients={ingredients}
      />
      <label className="checkbox-line">
        <input
          type="checkbox"
          checked={value.cook_now}
          onChange={(e) => update("cook_now", e.target.checked)}
        />
        Only recipes I can make entirely from my pantry
      </label>
      <p className="small muted">
        Strict pantry mode includes every required ingredient, even water and
        seasonings.
      </p>
      <IngredientField
        id="excluded"
        label="Ingredients to exclude"
        values={value.excluded_ingredients}
        onChange={(v) => update("excluded_ingredients", v)}
        ingredients={ingredients}
      />
      <fieldset>
        <legend>Dietary restrictions</legend>
        <div className="restriction-grid">
          {RESTRICTIONS.map((r) => (
            <label key={r} className="checkbox-line">
              <input
                type="checkbox"
                checked={value.restrictions.includes(r)}
                onChange={(e) =>
                  update(
                    "restrictions",
                    e.target.checked
                      ? [...value.restrictions, r]
                      : value.restrictions.filter((v: string) => v !== r),
                  )
                }
              />
              {["vegan", "vegetarian"].includes(r)
                ? r[0].toUpperCase() + r.slice(1)
                : "No " + r}
            </label>
          ))}
        </div>
      </fieldset>
      <p className="small muted">
        Choose dietary exclusions here rather than relying on craving wording.
        Costs are estimates, not current store quotes.
        {catalog && (
          <> Catalog snapshot: {new Date(catalog).toLocaleDateString()}.</>
        )}
      </p>
    </aside>
  );
}
