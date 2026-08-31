import { NextResponse } from "next/server";
import holdoutAccessData from "../data/holdout_access.json";

export async function GET() {
  return NextResponse.json(holdoutAccessData);
}
