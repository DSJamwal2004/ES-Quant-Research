import { NextResponse } from "next/server";
import frictionStressData from "../data/friction_stress.json";

export async function GET() {
  return NextResponse.json(frictionStressData);
}
