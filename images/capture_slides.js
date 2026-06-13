#!/usr/bin/env node
const puppeteer = require('/opt/homebrew/lib/node_modules/decktape/node_modules/puppeteer');
const path = require('path');
const fs = require('fs');

const slides = [
    { html: 'slide_01_cover.html', output: 'xiaohongshu_01_cover.png' },
    { html: 'slide_02_tech.html', output: 'xiaohongshu_02_tech.png' },
    { html: 'slide_03_features.html', output: 'xiaohongshu_03_features.png' },
    { html: 'slide_04_demo.html', output: 'xiaohongshu_04_demo.png' }
];

async function captureSlides() {
    const browser = await puppeteer.launch({
        headless: true,
        executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
        args: ['--no-sandbox', '--disable-setuid-sandbox']
    });

    const page = await browser.newPage();
    
    // Set viewport to 1080x1440 (3:4 ratio for Xiaohongshu)
    await page.setViewport({
        width: 1080,
        height: 1440,
        deviceScaleFactor: 2 // Retina quality
    });

    const imagesDir = __dirname;

    for (const slide of slides) {
        const htmlPath = path.join(imagesDir, slide.html);
        const outputPath = path.join(imagesDir, slide.output);
        
        console.log(`📸 Capturing ${slide.html}...`);
        
        // Load HTML file
        await page.goto(`file://${htmlPath}`, {
            waitUntil: 'networkidle0'
        });
        
        // Wait for animations to complete
        await new Promise(resolve => setTimeout(resolve, 1000));
        
        // Take screenshot
        await page.screenshot({
            path: outputPath,
            type: 'png',
            clip: {
                x: 0,
                y: 0,
                width: 1080,
                height: 1440
            }
        });
        
        console.log(`✅ Saved: ${outputPath}`);
    }

    await browser.close();
    console.log('\n🎉 All slides captured successfully!');
}

captureSlides().catch(err => {
    console.error('❌ Error:', err);
    process.exit(1);
});
