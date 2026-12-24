const guided = process.env.VERCEL && !process.env.NEXT_PUBLIC_API_URL
export default {
 devIndicators:false,
 async redirects(){return guided?[{source:'/',destination:'/demo.html',permanent:false}]:[]}
}
