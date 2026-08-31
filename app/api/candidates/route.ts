import { NextResponse } from "next/server";
import candidatesData from "../data/candidates.json";

export async function GET() {
  return NextResponse.json(candidatesData);
}
