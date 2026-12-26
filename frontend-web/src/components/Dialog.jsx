import { useEffect, useRef } from "react";
import { X } from "lucide-react";
export function Modal({ title, close, children }) {
  const ref = useRef();
  useEffect(() => {
    ref.current.showModal();
  }, []);
  return (
    <dialog
      aria-label={title}
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <section className="p-6">
        <div className="between mb-5">
          <h2>{title}</h2>
          <button aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </section>
    </dialog>
  );
}
export function Field({ label, name, type = "text", options, ...rest }) {
  return (
    <label>
      {label}
      {options ? (
        <select name={name} required {...rest}>
          {options.map((o) => (
            <option key={o}>{o}</option>
          ))}
        </select>
      ) : (
        <input
          name={name}
          type={type}
          required
          maxLength={65}
          pattern={type === "text" ? ".*\\S.*" : undefined}
          {...rest}
        />
      )}
    </label>
  );
}
