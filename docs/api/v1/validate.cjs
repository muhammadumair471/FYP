// Offline contract checks only. No HTTP requests or live resources.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const Parser = require('@apidevtools/swagger-parser')
const Ajv = require('ajv/dist/2020')
const formats = require('ajv-formats')
const source = require('./openapi.json')
const reference = fs.readFileSync(path.join(__dirname, 'ENDPOINTS.md'), 'utf8')
async function run() {
  assert.equal(source.servers[0].url, '/api/v1')
  const api = await Parser.validate(structuredClone(source), {resolve:{external:false}})
  const ajv = new Ajv({strict:false,allErrors:true})
  formats(ajv)
  let examples=0, operations=0
  const ids=new Set()
  function check(s,v,label) {
    const validate=ajv.compile(s)
    assert(validate(v),label+' '+ajv.errorsText(validate.errors))
    examples++
  }
  for(const [url,methods] of Object.entries(api.paths)){
    for(const [method,op] of Object.entries(methods)){
      const key=method.toUpperCase()+' /api/v1'+url
      assert(reference.includes('· '+key+'\n'),key)
      assert(op['x-allowed-roles'] && op.description && !ids.has(op.operationId),key)
      ids.add(op.operationId)
      operations++
      const paths=op.parameters.filter(p=>p.in==='path').map(p=>p.name)
      assert.deepEqual(paths,Array.from(url.matchAll(/\{(\w+)\}/g),m=>m[1]),key)
      for(const p of op.parameters)check(p.schema,p.example,key+' '+p.name)
      const req=op.requestBody?.content['application/json']
      if(req)check(req.schema,req.example,key+' request')
      assert(Object.keys(op.responses).some(n=>n.startsWith('2')),key)
      for(const [status,reply] of Object.entries(op.responses)){
        const json=reply.content?.['application/json']
        if(json)check(json.schema,json.example,key+' '+status)
        if(Number(status)>=400)assert.equal(json.schema,api.components.schemas.Error)
      }
    }
  }
  const invalid=(url,body)=>{
    const s=api.paths[url].post.requestBody.content['application/json'].schema
    assert.equal(ajv.compile(s)(body),false,url)
  }
  invalid('/users/me/roles',{role:'admin'})
  invalid('/loads',{weight_kg:'0.000'})
  invalid('/loads',{customer_id:'00000000-0000-4000-8000-000000000001'})
  invalid('/loads/{loadId}/offers',{price_pkr:'-1.00'})
  invalid('/loads/{loadId}/offers',{price_pkr:'0.00'})
  invalid('/bookings/{bookingId}/arrangements',{event:'paid'})
  const input=url=>api.paths[url].post.requestBody.content['application/json'].example
  const trip='/companies/{companyId}/trips'
  invalid(trip,{...input(trip),internal_job_id:input(trip).booking_id})
  const truck='/companies/{companyId}/vehicles'
  const missing={...input(truck)}
  delete missing.capacity_kg
  invalid(truck,missing)
  const price=api.paths['/ai/price-estimate'].post.responses['200'].content['application/json']
  assert.equal(price.example.status,'unavailable')
  assert.equal(ajv.compile(price.schema)({...price.example,amount_pkr:'100.00'}),false)
  console.log('PASS',operations,'operations,',Object.keys(api.paths).length,'paths,',examples,'example checks, 9 negative schema checks')
}
run().catch(e=>{console.error(e.message);process.exitCode=1})

