package com.crazymotives.junction;

import com.mojang.serialization.MapCodec;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.RandomSource;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.InsideBlockEffectApplier;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.BaseRailBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.EntityBlock;
import net.minecraft.world.level.block.Mirror;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.block.state.properties.BooleanProperty;
import net.minecraft.world.level.block.state.properties.EnumProperty;
import net.minecraft.world.level.block.state.properties.Property;
import net.minecraft.world.level.block.state.properties.RailShape;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import org.jspecify.annotations.Nullable;

/**
 * A junction (switch) rail.
 *
 * <p>It behaves exactly like a vanilla rail - it connects, curves, can be
 * placed anywhere a rail can and it is part of {@code #minecraft:rails} - but
 * it can also actively re-shape itself when a minecart rolls onto it:
 *
 * <ol>
 *   <li>If the cart carries a destination (see {@link CartDestination}) and the
 *       junction has a binding for that destination, the rail bends so the cart
 *       leaves towards the bound direction.</li>
 *   <li>Otherwise, if the junction is redstone powered and a redstone exit
 *       direction has been configured, the cart leaves that way.</li>
 *   <li>Otherwise nothing happens and the rail keeps whatever shape it had -
 *       i.e. plain vanilla behaviour.</li>
 * </ol>
 *
 * <p>Configuration is done in-world, no GUI:
 * <ul>
 *   <li>right-click with a <em>named</em> Destination Tag: bind that
 *       destination to the direction <em>you</em> are facing.</li>
 *   <li>sneak + right-click with a named Destination Tag: remove that binding.</li>
 *   <li>right-click with an empty hand: cycle the redstone exit direction
 *       north -> east -> south -> west -> off.</li>
 * </ul>
 */
public class JunctionRailBlock extends BaseRailBlock implements EntityBlock {

	public static final MapCodec<JunctionRailBlock> CODEC = simpleCodec(JunctionRailBlock::new);
	public static final EnumProperty<RailShape> SHAPE = BlockStateProperties.RAIL_SHAPE;
	public static final BooleanProperty POWERED = BlockStateProperties.POWERED;

	/** How long after routing a cart the switch waits before springing back. */
	private static final int RESET_DELAY_TICKS = 4;

	public JunctionRailBlock(Properties properties) {
		super(false, properties);
		this.registerDefaultState(this.stateDefinition.any()
				.setValue(SHAPE, RailShape.NORTH_SOUTH)
				.setValue(POWERED, Boolean.FALSE)
				.setValue(WATERLOGGED, Boolean.FALSE));
	}

	@Override
	protected MapCodec<JunctionRailBlock> codec() {
		return CODEC;
	}

	@Override
	public Property<RailShape> getShapeProperty() {
		return SHAPE;
	}

	@Override
	protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
		builder.add(SHAPE, POWERED, WATERLOGGED);
	}

	/** Called by {@link BaseRailBlock#neighborChanged}: only track the redstone signal, never re-curve. */
	@Override
	protected void updateState(BlockState state, Level level, BlockPos pos, Block block) {
		boolean signal = level.hasNeighborSignal(pos);
		if (state.getValue(POWERED) != signal) {
			level.setBlock(pos, state.setValue(POWERED, signal), Block.UPDATE_CLIENTS);
		}
	}

	@Override
	protected BlockState rotate(BlockState state, Rotation rotation) {
		return state.setValue(SHAPE, this.rotate(state.getValue(SHAPE), rotation));
	}

	@Override
	protected BlockState mirror(BlockState state, Mirror mirror) {
		return state.setValue(SHAPE, this.mirror(state.getValue(SHAPE), mirror));
	}

	// ---------------------------------------------------------------- routing

	@Override
	protected void entityInside(BlockState state, Level level, BlockPos pos, Entity entity,
			InsideBlockEffectApplier applier, boolean flag) {
		if (level.isClientSide() || !(entity instanceof AbstractMinecart cart)) {
			return;
		}
		if (!(level.getBlockEntity(pos) instanceof JunctionRailBlockEntity junction)) {
			return;
		}

		Direction exit = null;
		String destination = CartDestination.get(cart);
		if (destination != null) {
			exit = junction.getBinding(destination);
		}
		if (exit == null && state.getValue(POWERED)) {
			exit = junction.getRedstoneExit();
		}

		RailShape target;
		if (exit == null) {
			junction.setRouting(false);
			// Nothing to route: this cart must see the junction's resting shape.
			// Without this a switch that threw the previous cart onto a branch
			// stays bent and derails all following main-line traffic.
			target = junction.getIdleShape();
		} else {
			if (!junction.isRouting()) {
				// Whatever the junction looked like when this cart arrived is
				// exactly what it has to look like again once the cart is gone.
				junction.setIdleShape(state.getValue(SHAPE));
				junction.setRouting(true);
			}
			target = shapeConnecting(entrySideOf(cart, exit), exit);
		}

		if (target != null && state.getValue(SHAPE) != target) {
			// UPDATE_CLIENTS only: a full block update would make the neighbouring
			// rails immediately curve our switch back to its "natural" shape.
			level.setBlock(pos, state.setValue(SHAPE, target), Block.UPDATE_CLIENTS);
		}
		if (exit != null && level instanceof ServerLevel serverLevel) {
			// Put the switch back once the cart has cleared it.
			serverLevel.scheduleTick(pos, this, RESET_DELAY_TICKS);
		}
	}

	/**
	 * Scheduled after a cart has been routed: restores the junction's resting
	 * shape once the block is clear again, so the branch is only "thrown" while
	 * a cart is actually being routed.
	 */
	@Override
	protected void tick(BlockState state, ServerLevel level, BlockPos pos, RandomSource random) {
		if (!(level.getBlockEntity(pos) instanceof JunctionRailBlockEntity junction)) {
			return;
		}
		RailShape idle = junction.getIdleShape();
		if (idle == null || state.getValue(SHAPE) == idle) {
			junction.setRouting(false);
			return;
		}
		AABB box = new AABB(pos).inflate(0.25);
		if (!level.getEntitiesOfClass(AbstractMinecart.class, box).isEmpty()) {
			level.scheduleTick(pos, this, RESET_DELAY_TICKS);
			return;
		}
		junction.setRouting(false);
		level.setBlock(pos, state.setValue(SHAPE, idle), Block.UPDATE_CLIENTS);
	}

	/** Records the shape a freshly placed junction should return to. */
	@Override
	protected void onPlace(BlockState state, Level level, BlockPos pos, BlockState oldState, boolean movedByPiston) {
		super.onPlace(state, level, pos, oldState, movedByPiston);
		if (!level.isClientSide()
				&& level.getBlockEntity(pos) instanceof JunctionRailBlockEntity junction
				&& junction.getIdleShape() == null) {
			junction.setIdleShape(state.getValue(SHAPE));
		}
	}

	/** The side the cart came in from, derived from its velocity. */
	private static Direction entrySideOf(AbstractMinecart cart, Direction exit) {
		Vec3 v = cart.getDeltaMovement();
		if (Math.abs(v.x) < 1.0E-4 && Math.abs(v.z) < 1.0E-4) {
			return exit.getOpposite();
		}
		Direction moving = Math.abs(v.x) > Math.abs(v.z)
				? (v.x > 0 ? Direction.EAST : Direction.WEST)
				: (v.z > 0 ? Direction.SOUTH : Direction.NORTH);
		return moving.getOpposite();
	}

	/** The rail shape joining two different horizontal sides of the block, or {@code null}. */
	public static @Nullable RailShape shapeConnecting(Direction a, Direction b) {
		if (a == b) {
			return null;
		}
		if (a.getAxis() == b.getAxis()) {
			return a.getAxis() == Direction.Axis.X ? RailShape.EAST_WEST : RailShape.NORTH_SOUTH;
		}
		boolean north = a == Direction.NORTH || b == Direction.NORTH;
		boolean east = a == Direction.EAST || b == Direction.EAST;
		if (north) {
			return east ? RailShape.NORTH_EAST : RailShape.NORTH_WEST;
		}
		return east ? RailShape.SOUTH_EAST : RailShape.SOUTH_WEST;
	}

	// ---------------------------------------------------------------- configuration

	@Override
	protected InteractionResult useItemOn(ItemStack stack, BlockState state, Level level, BlockPos pos,
			Player player, InteractionHand hand, BlockHitResult hit) {
		if (!stack.is(ModJunction.DESTINATION_TAG)) {
			return InteractionResult.TRY_WITH_EMPTY_HAND;
		}
		if (level.isClientSide()) {
			return InteractionResult.SUCCESS;
		}
		String destination = CartDestination.nameOf(stack);
		if (destination == null) {
			player.sendSystemMessage(Component.literal(
					"This Destination Tag has no name - rename it in an anvil first."));
			return InteractionResult.SUCCESS_SERVER;
		}
		if (!(level.getBlockEntity(pos) instanceof JunctionRailBlockEntity junction)) {
			return InteractionResult.SUCCESS_SERVER;
		}
		if (player.isShiftKeyDown()) {
			junction.removeBinding(destination);
			player.sendSystemMessage(Component.literal("Junction: removed route for \"" + destination + "\"."));
		} else {
			Direction dir = player.getDirection();
			junction.setBinding(destination, dir);
			player.sendSystemMessage(Component.literal(
					"Junction: \"" + destination + "\" -> " + dir.getName() + "."));
		}
		return InteractionResult.SUCCESS_SERVER;
	}

	@Override
	protected InteractionResult useWithoutItem(BlockState state, Level level, BlockPos pos, Player player,
			BlockHitResult hit) {
		// Only react to a genuinely empty hand, so that holding a block and
		// right-clicking a junction still places that block.
		if (!player.getMainHandItem().isEmpty()) {
			return InteractionResult.PASS;
		}
		if (level.isClientSide()) {
			return InteractionResult.SUCCESS;
		}
		if (!(level.getBlockEntity(pos) instanceof JunctionRailBlockEntity junction)) {
			return InteractionResult.PASS;
		}
		Direction next = junction.cycleRedstoneExit();
		player.sendSystemMessage(Component.literal("Junction: redstone exit "
				+ (next == null ? "off" : next.getName()) + "."));
		return InteractionResult.SUCCESS_SERVER;
	}

	// ---------------------------------------------------------------- block entity

	@Override
	public @Nullable BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
		return new JunctionRailBlockEntity(pos, state);
	}
}
