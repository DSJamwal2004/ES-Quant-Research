import { NextResponse } from "next/server";
import validationData from "../data/validation_results.json";

export async function GET() {
  return NextResponse.json(validationData);
}
