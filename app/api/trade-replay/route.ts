import { NextResponse } from "next/server";
import tradeReplayData from "../data/trade_replay.json";

export async function GET() {
  return NextResponse.json(tradeReplayData);
}
