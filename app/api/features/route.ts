import { NextResponse } from "next/server";
import featuresData from "../data/feature_metadata.json";

export async function GET() {
  return NextResponse.json(featuresData);
}
