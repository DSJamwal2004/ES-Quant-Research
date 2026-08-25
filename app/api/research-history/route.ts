import { NextResponse } from "next/server";
import researchHistoryData from "../data/research_history.json";

export async function GET() {
  return NextResponse.json(researchHistoryData);
}
