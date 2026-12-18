<template>
  <div class="flex flex-col gap-4">
    <h1 class="text-2xl font-bold">Page introuvable</h1>
    <p>Cette page n’existe pas. Le lien est peut-être faux.</p>
    <p>
      <RouterLink
        to="/"
        class="text-cordeau min-h-touch inline-flex items-center font-bold underline"
        >Retour à l’accueil</RouterLink
      >
    </p>
  </div>
</template>
