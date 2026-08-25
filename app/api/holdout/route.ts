import { NextResponse } from "next/server";
import holdoutData from "../data/holdout_results.json";

export async function GET() {
  return NextResponse.json(holdoutData);
}
