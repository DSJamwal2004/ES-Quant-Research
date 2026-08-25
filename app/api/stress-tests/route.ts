import { NextResponse } from "next/server";
import stressTestsData from "../data/stress_test_results.json";

export async function GET() {
  return NextResponse.json(stressTestsData);
}
