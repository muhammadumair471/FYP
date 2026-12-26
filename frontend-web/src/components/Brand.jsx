import { Link } from "react-router-dom";
export default function Brand() {
  return (
    <Link to="/" className="brand">
      <svg aria-hidden="true" viewBox="0 0 52 40" width="47">
        <path
          fill="#009968"
          d="M10 3h23c25 0 19 34-4 34H6l5-9h18c11 0 14-16 3-16H5zM4 16h23l-5 8H0z"
        />
      </svg>
      Dispatch<span>AI</span>
    </Link>
  );
}
