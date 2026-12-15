import {rename} from 'node:fs/promises'
import {chromium} from 'playwright'
import {fileURLToPath} from 'node:url'
const browser=await chromium.launch()
try{
 const page=await browser.newPage()
 await page.goto(new URL('../docs/PROJECT_DOCUMENTATION.html',import.meta.url).href)
 await page.emulateMedia({media:'print'})
 const layout=await page.locator('.page').evaluateAll(pages=>pages.map((p,i)=>{
  const footer=p.querySelector('footer').getBoundingClientRect()
  const bottom=Math.max(...[...p.children].filter(child=>child.tagName!=='FOOTER').map(child=>child.getBoundingClientRect().bottom))
  return {page:i+1,content:p.scrollHeight,height:p.clientHeight,overflow:p.scrollHeight>p.clientHeight+1,footerOverlap:bottom>footer.top-2}
 }))
 console.log(JSON.stringify(layout))
 if(layout.some(p=>p.overflow||p.footerOverlap))throw Error('Documentation page content overflows or overlaps footer')
 await page.pdf({path:fileURLToPath(new URL('../docs/PROJECT_DOCUMENTATION.next.pdf',import.meta.url)),printBackground:true,preferCSSPageSize:true})
 await rename(fileURLToPath(new URL('../docs/PROJECT_DOCUMENTATION.next.pdf',import.meta.url)),fileURLToPath(new URL('../docs/PROJECT_DOCUMENTATION.pdf',import.meta.url)))
}finally{await browser.close()}
