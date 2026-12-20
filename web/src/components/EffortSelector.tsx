export const effortLevels = ["low", "medium", "high"] as const;
export type EffortLevel = (typeof effortLevels)[number];

interface EffortSelectorProps {
  value?: EffortLevel;
  onChange?: (value: EffortLevel) => void;
}

export function EffortSelector({
  value = "medium",
  onChange,
}: EffortSelectorProps) {
  return (
    <label className="field">
      <span>Reasoning effort</span>
      <select
        value={value}
        onChange={(e) => onChange?.(e.target.value as EffortLevel)}
      >
        {effortLevels.map((effort) => (
          <option key={effort} value={effort}>
            {effort.charAt(0).toUpperCase() + effort.slice(1)}
          </option>
        ))}
      </select>
    </label>
  );
}