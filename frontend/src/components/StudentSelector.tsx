import type { StudentOption } from '../types';

interface Props {
  students: StudentOption[];
  value: string;
  onChange: (id: string) => void;
}

export function StudentSelector({ students, value, onChange }: Props) {
  return (
    <div className="student-selector">
      <label htmlFor="student">Logged in as</label>
      <select
        id="student"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {students.map((s) => (
          <option key={s.id} value={s.id}>
            {s.label}
          </option>
        ))}
      </select>
    </div>
  );
}
