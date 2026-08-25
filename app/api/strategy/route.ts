import { NextResponse } from "next/server";
import strategyData from "../data/strategy_results.json";

export async function GET() {
  return NextResponse.json(strategyData);
}
