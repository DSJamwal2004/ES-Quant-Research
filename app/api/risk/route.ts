import { NextResponse } from "next/server";
import riskData from "../data/risk_results.json";

export async function GET() {
  return NextResponse.json(riskData);
}
