export const money = (n) => "PKR " + Number(n).toLocaleString("en-US");
export const display = (d) =>
  new Date(d + "T12:00").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
