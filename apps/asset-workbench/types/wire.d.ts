// Short names for the generated API types (api.d.ts, from schemas/workbench-api), global
// so any module's JSDoc can say {Answer<"getProjectState">} without an import:
//   Answer<op>  the JSON a successful call answers (its 200 or 201)
//   BodyOf<op>  the JSON body a call sends (not `Body`, which is the DOM's fetch Body)
//   Schema<name> a named schema, as components/schemas spells it
// `op` is the operationId the schema gives the route.

type WireOperations = import("./api").operations;
type WireJson<R> = R extends { content: { "application/json": infer J } } ? J : never;

type Answer<Op extends keyof WireOperations> =
  WireOperations[Op]["responses"] extends infer R
    ? R extends { 200: infer Ok } ? WireJson<Ok>
    : R extends { 201: infer Made } ? WireJson<Made>
    : never
    : never;

type BodyOf<Op extends keyof WireOperations> =
  WireOperations[Op] extends { requestBody?: infer B } ? WireJson<NonNullable<B>> : never;

type Schema<Name extends keyof import("./api").components["schemas"]> =
  import("./api").components["schemas"][Name];
