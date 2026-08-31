import { NextResponse } from "next/server";
import modelResultsData from "../data/model_results.json";

export async function GET() {
  return NextResponse.json(modelResultsData);
}
