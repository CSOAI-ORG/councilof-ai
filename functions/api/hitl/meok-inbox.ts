import { readMeokInbox } from "../../_lib/meok-inbox-core.mjs";
type Env={ MEOK_INBOX_READ_TOKEN?:string; MEOK_INBOX?:Fetcher };
export const onRequest: PagesFunction<Env> = ({request,env}) => readMeokInbox(request,env);
