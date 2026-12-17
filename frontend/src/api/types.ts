// Friendly names for the types generated from the backend's OpenAPI schema.
// Regenerate schema.d.ts with `npm run gen:api` (backend must be running) whenever the API changes.
import type { components } from './schema'

type S = components['schemas']

export type MatchSummary = S['MatchSummary']
export type MatchDetail = S['MatchDetail']
export type MatchPage = S['Page_MatchSummary_']
export type Scorecard = S['Scorecard']
export type InningsScorecard = S['InningsScorecard']
export type BattingEntry = S['BattingEntry']
export type BowlingEntry = S['BowlingEntry']
export type SourceRef = S['SourceRef']
export type DataSource = S['DataSourceRead']
export type Team = S['TeamRead']
export type DataKind = SourceRef['kind']
export type PlayerSearchResult = S['PlayerSearchResult']
export type PlayerProfile = S['PlayerProfile']
export type BattingCareer = S['BattingCareer']
export type BowlingCareer = S['BowlingCareer']
export type PlayerInnings = S['PlayerInnings']
export type BattingInningsEntry = S['BattingInningsEntry']
export type BattingLeader = S['BattingLeader']
export type BowlingLeader = S['BowlingLeader']
export type HeadToHead = S['HeadToHead']
export type MatchProgression = S['MatchProgression']
export type InningsProgression = S['InningsProgression']
