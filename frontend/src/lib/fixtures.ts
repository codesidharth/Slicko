/**
 * DEMO FIXTURES — layout only. Replace with the catalog API (Module 2)
 * once its contract is published. Do not treat these as real catalog data.
 */
export interface CategoryFixture {
  slug: string
  name: string
  blurb: string
  image?: string
}

export const categoryFixtures: CategoryFixture[] = [
  { slug: 'fashion', name: 'Fashion', blurb: 'Outerwear, essentials and everyday layers', image: '/images/cat-fashion.jpg' },
  { slug: 'footwear', name: 'Footwear', blurb: 'Sneakers, boots and sandals', image: '/images/cat-footwear.png' },
  { slug: 'home', name: 'Home', blurb: 'Lighting, ceramics and objects', image: '/images/cat-home.png' },
  { slug: 'tech', name: 'Tech', blurb: 'Audio, wearables and accessories', image: '/images/cat-tech.png' },
  { slug: 'beauty', name: 'Beauty', blurb: 'Skincare and grooming', image: '/images/cat-beauty.jpg' },
  { slug: 'kids', name: 'Kids', blurb: 'Clothing and play', image: '/images/cat-kids.jpg' },
]
