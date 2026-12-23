import NeuralSymbolClient from "./NeuralSymbolClient";

export function generateStaticParams() {
  return [
    { symbol: "ndx" },
    { symbol: "dax" },
    { symbol: "xauusd" },
    { symbol: "usoil" },
    { symbol: "nasdaq" },
    { symbol: "gold" },
    { symbol: "oil" },
  ];
}

export default function NeuralSymbolPage() {
  return <NeuralSymbolClient />;
}
