/**
 * PayMind AI — WDK Wallet Setup
 *
 * Generates a BIP-39 seed phrase via Tether WDK, derives the Sepolia wallet
 * address, and appends the credentials to backend/.env automatically.
 *
 * Run once:  node setup.js
 */

import WDK from '@tetherto/wdk'
import WalletManagerEvm from '@tetherto/wdk-wallet-evm'
import { config } from 'dotenv'
import { dirname, join } from 'path'
import { fileURLToPath } from 'url'
import { readFileSync, writeFileSync } from 'fs'

const __dirname = dirname(fileURLToPath(import.meta.url))
const envPath   = join(__dirname, '../backend/.env')

config({ path: envPath })

async function getWdkAddress(seedPhrase) {
  const wdk = new WDK(seedPhrase)
    .registerWallet('sepolia', WalletManagerEvm, {
      provider: process.env.WEB3_RPC_URL || 'https://rpc.sepolia.org',
    })
  const account = await wdk.getAccount('sepolia', 0)
  return account.getAddress()
}

const existing = process.env.WDK_SEED_PHRASE

if (existing) {
  console.log('[WDK Setup] WDK_SEED_PHRASE already set.')
  const address = await getWdkAddress(existing)
  console.log('[WDK Setup] Wallet address:', address)
} else {
  const seedPhrase = WDK.getRandomSeedPhrase()
  const address    = await getWdkAddress(seedPhrase)

  console.log('\n=== PayMind AI — WDK Wallet Generated ===')
  console.log('Seed Phrase  :', seedPhrase)
  console.log('Address      :', address)
  console.log('=========================================\n')

  // Append to .env
  const current = readFileSync(envPath, 'utf8')
  const addition = [
    `WDK_SEED_PHRASE="${seedPhrase}"`,
    `WDK_SERVICE_URL=http://localhost:3001`,
    `WDK_TREASURY_ADDRESS=0xC86Deae23347f587c49c23c0eC5a7bCa311fcAfA`,
  ].join('\n')

  writeFileSync(envPath, current.trimEnd() + '\n' + addition + '\n')
  console.log('✅ Saved WDK_SEED_PHRASE + WDK_SERVICE_URL to backend/.env\n')
  console.log('⚠  Next step: fund this wallet with a small amount of Sepolia ETH:')
  console.log(`   Address: ${address}`)
  console.log('   Faucet : https://cloud.google.com/application/web3/faucet/ethereum/sepolia\n')
}

process.exit(0)
