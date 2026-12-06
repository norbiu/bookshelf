import { ro } from "../i18n/ro";

/** All / Yes / No selector for an optional boolean filter. */
export function TriStateSelect({
  id,
  label,
  value,
  onChange,
}: {
  id: string;
  label: string;
  value: boolean | null;
  onChange: (value: boolean | null) => void;
}) {
  const current = value === null ? "" : String(value);
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <select
        id={id}
        value={current}
        onChange={(e) => onChange(e.target.value === "" ? null : e.target.value === "true")}
      >
        <option value="">{ro.common.all}</option>
        <option value="true">{ro.common.yes}</option>
        <option value="false">{ro.common.no}</option>
      </select>
    </div>
  );
}
