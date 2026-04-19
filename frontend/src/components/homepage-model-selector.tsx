"use client";

import { useEffect, useState } from "react";
import ModelSelector, { loadSelectedModel } from "@/components/model-selector";

/** Homepage wrapper: holds its own state so the page itself can stay a server component. */
export default function HomepageModelSelector() {
  const [model, setModel] = useState<string>(loadSelectedModel());
  useEffect(() => {
    setModel(loadSelectedModel());
  }, []);
  return <ModelSelector value={model} onChange={setModel} />;
}
