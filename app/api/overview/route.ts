import { NextResponse } from "next/server";
import overviewData from "../data/overview.json";

export async function GET() {
  return NextResponse.json(overviewData);
}
