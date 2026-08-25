import { NextResponse } from "next/server";
import modelData from "../data/model_metadata.json";

export async function GET() {
  return NextResponse.json(modelData);
}
